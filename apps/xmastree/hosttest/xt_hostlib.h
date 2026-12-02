/* Shared host-test support for the XMASTREE scene lane: synthetic
 * decoration defs, byte-exact room and tree meta, and the hook stubs. The
 * PRODUCTION .c files are #included after this, never copied. */
#ifndef XT_HOSTLIB_H
#define XT_HOSTLIB_H
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../xt_scene.h"

#ifndef OS88_FERR_NODISK                 /* apps/cc/os88.h on the target */
#define OS88_FERR_NODISK 1
#define OS88_FERR_IO 2
#define OS88_FERR_NOENT 4
#define OS88_FERR_FULL 6
#define OS88_FERR_DIRFULL 7
#define OS88_FERR_PROT 8
#define OS88_FERR_WPROT 9
#define OS88_FERR_BIG 10
#endif
#define HU __attribute__((unused))
static unsigned checks;
#define CHECK(x) do { checks++; if (!(x)) { fprintf(stderr, "%s:%d: CHECK failed: %s\n", __FILE__, __LINE__, #x); exit(1); } } while (0)

static HU void put16(unsigned char *p, unsigned v) { p[0] = (unsigned char)(v & 255); p[1] = (unsigned char)((v >> 8) & 255); }

/* ------------------------------------------------------------------ defs */
typedef struct { unsigned char id, cat, surf, flags, nvar, nframes, w, h, px, py; } HDef;
#define S(b) (1 << (b))
static const HDef h_defs[] = {
    { 1, 0, S(XT_S_TREE), 0, 8, 1, 8, 8, 4, 4 },                          /* Bauble */
    { 4, 0, S(XT_S_TREE), 0, 2, 1, 10, 10, 5, 5 },                        /* Snowflake */
    { 10, 2, S(XT_S_TOPPER), 0, 2, 1, 16, 16, 8, 16 },                    /* Star topper */
    { 13, 2, S(XT_S_DRAPE), XT_DF_PATH, 3, 1, 6, 6, 3, 3 },               /* Tinsel garland */
    { 15, 2, S(XT_S_STRING), XT_DF_PATH, 4, 2, 4, 4, 2, 2 },              /* Light string */
    { 20, 1, S(XT_S_FLOOR), 0, 6, 1, 24, 24, 12, 24 },                    /* Gift cube */
    { 24, 1, S(XT_S_FLOOR), XT_DF_UNIQUE, 2, 3, 24, 20, 12, 20 },         /* Cat */
    { 25, 1, S(XT_S_WALL), 0, 2, 1, 30, 30, 15, 15 },                     /* Wreath */
    { 26, 1, S(XT_S_SHELF) | S(XT_S_WALL), XT_DF_HANG, 4, 1, 14, 24, 7, 0 }, /* Stocking */
    { 27, 1, S(XT_S_WALL), 0, 1, 1, 8, 8, 4, 4 },                         /* Plaque */
    { 29, 1, S(XT_S_SHELF) | S(XT_S_FLOOR), 0, 3, 2, 12, 20, 6, 20 },     /* Candles */
    { 31, 1, S(XT_S_FLOORBACK), 0, 3, 1, 80, 40, 40, 20 },                /* Rug */
    { 32, 1, S(XT_S_FLOORBACK), XT_DF_SNAPBASE, 3, 1, 100, 24, 50, 12 },  /* Tree skirt */
};
static unsigned h_defrecs;
int xt_defrec(XTWord id, XTByte *dst)
{
    unsigned i;
    h_defrecs++;
    for (i = 0; i < sizeof(h_defs) / sizeof(h_defs[0]); i++)
        if (h_defs[i].id == id) {
            memset(dst, 0, 16);
            dst[0] = h_defs[i].id; dst[1] = h_defs[i].cat; dst[2] = h_defs[i].surf; dst[3] = h_defs[i].flags;
            dst[4] = h_defs[i].nvar; dst[5] = h_defs[i].nframes;
            dst[8] = h_defs[i].w; dst[9] = h_defs[i].h; dst[10] = h_defs[i].px; dst[11] = h_defs[i].py;
            return 1;
        }
    return 0;
}

/* ------------------------------------------------------------ room meta */
static HU unsigned room_cell(int id, int cx, int cy)
{
    if (id == 2) return cy < 16 ? 1 : (cy >= 28 ? 2 : 0);
    if (cx >= 2 && cx <= 9 && cy >= 5 && cy <= 17) return 0;      /* the window */
    return cy <= 27 ? 1 : 2;
}
static HU unsigned build_room(int id, unsigned char *m)
{
    int cx, cy, idx;
    memset(m, 0, XT_RM_LEN);
    m[XT_RM_ID] = (unsigned char)id;
    if (id == 2) {                                   /* plain room: one anchor, no shelf, no heat, no glass */
        m[XT_RM_NANCHOR] = 1; m[XT_RM_NSHELF] = 0;
        put16(m + XT_RM_ANCHOR, 200); put16(m + XT_RM_ANCHOR + 2, 310);
    } else {
        m[XT_RM_FLAGS] = id == 3 ? 3 : 1;            /* fireplace / stove */
        m[XT_RM_NANCHOR] = id == 3 ? 2 : 3; m[XT_RM_NSHELF] = 2;
        put16(m + XT_RM_ANCHOR, 224); put16(m + XT_RM_ANCHOR + 2, 320);
        put16(m + XT_RM_ANCHOR + 4, 100); put16(m + XT_RM_ANCHOR + 6, 320);
        put16(m + XT_RM_ANCHOR + 8, 350); put16(m + XT_RM_ANCHOR + 10, 320);
        put16(m + XT_RM_HEAT, 176); put16(m + XT_RM_HEAT + 2, 176); put16(m + XT_RM_HEAT + 4, 64); put16(m + XT_RM_HEAT + 6, 48);
        put16(m + XT_RM_GLASS, 16); put16(m + XT_RM_GLASS + 2, 40); m[XT_RM_GLASS + 4] = 8; put16(m + XT_RM_GLASS + 6, 100);
        put16(m + XT_RM_SHELF, 150); put16(m + XT_RM_SHELF + 2, 300); put16(m + XT_RM_SHELF + 4, 180);
        put16(m + XT_RM_SHELF + 6, 16); put16(m + XT_RM_SHELF + 8, 80); put16(m + XT_RM_SHELF + 10, 150);
    }
    for (cy = 0; cy < 42; cy++)
        for (cx = 0; cx < 56; cx++) {
            idx = cy * 56 + cx;
            m[XT_RM_GRID + (idx >> 2)] |= (unsigned char)(room_cell(id, cx, cy) << ((idx & 3) * 2));
        }
    return XT_RM_LEN;
}

/* ------------------------------------------------------------ tree meta */
static HU void tree_dims(int id, int *w, int *h, int *gw, int *gh)
{
    if (id == 2) { *w = 64; *h = 80; *gw = 16; *gh = 20; }
    else { *w = 96; *h = 120; *gw = 24; *gh = 30; }
}
static HU int tree_foliage(int id, int cx, int cy, int standcells)
{
    int hw, c = id == 2 ? 7 : 11;
    if (cy >= standcells) return 0;
    if (id == 3) return (cx + cy) % 3 == 0 && cy > 3;            /* sparse: scattered cells */
    if (id == 4) return (cx < 2 && cy < 2) || (cx >= 22 && cy >= 24);   /* two far corners, a hole between */
    hw = id == 2 ? (cy * 7) / 15 : (cy * 10) / 25;
    return cx >= c - hw && cx <= c + 1 + hw;
}
static HU unsigned build_tree(int id, unsigned char *m)
{
    int w, h, gw, gh, cx, cy, idx, i, off, np, standy;
    unsigned n;
    static const unsigned char pts1[3][3][2] = { { {24,30}, {48,36}, {72,30} },
                                                 { {16,44}, {48,50}, {80,44} },
                                                 { {30,20}, {48,26}, {66,20} } };
    static const unsigned char pts2[1][3][2] = { { {12,20}, {32,24}, {52,20} } };
    tree_dims(id, &w, &h, &gw, &gh);
    standy = id == 2 ? 64 : 104;
    memset(m, 0, XT_TREEMETA_MAX);
    m[XT_TM_ID] = (unsigned char)id;
    put16(m + XT_TM_W, (unsigned)w); put16(m + XT_TM_H, (unsigned)h);
    put16(m + XT_TM_PIVX, (unsigned)(w / 2)); put16(m + XT_TM_PIVY, (unsigned)(h - 4));
    put16(m + XT_TM_STANDY, (unsigned)standy);
    m[XT_TM_NTOP] = id == 2 ? 1 : 2;
    m[XT_TM_NDRAPE] = id == 2 ? 1 : 2; m[XT_TM_NSTRING] = id == 2 ? 0 : 1;
    put16(m + XT_TM_TOPPER, (unsigned)(w / 2)); put16(m + XT_TM_TOPPER + 2, 4);
    put16(m + XT_TM_TOPPER + 4, (unsigned)(w / 2 - 16)); put16(m + XT_TM_TOPPER + 6, 24);
    m[XT_TM_GW] = (unsigned char)gw; m[XT_TM_GH] = (unsigned char)gh;
    for (cy = 0; cy < gh; cy++)
        for (cx = 0; cx < gw; cx++)
            if (tree_foliage(id, cx, cy, standy / 4)) { idx = cy * gw + cx; m[XT_TM_GRID + (idx >> 3)] |= (unsigned char)(1 << (idx & 7)); }
    off = XT_TM_GRID + (gw * gh + 7) / 8;
    np = m[XT_TM_NDRAPE] + m[XT_TM_NSTRING];
    for (i = 0; i < np; i++) {
        m[off++] = 3;
        for (n = 0; n < 3; n++) {
            m[off++] = id == 2 ? pts2[i][n][0] : pts1[i][n][0];
            m[off++] = id == 2 ? pts2[i][n][1] : pts1[i][n][1];
        }
    }
    return (unsigned)off;
}

/* ----------------------------------------------------------------- hooks */
static int h_fail_meta, h_fail_act, h_acts, h_metas, h_data_depth, h_enter_fail, h_opaque_off = -1;
static int h_dirty_n, h_dirty[256][4];
XTWord xt_hook_meta(XTWord kind, XTWord id, XTByte *dst, XTWord cap)
{
    unsigned n;
    h_metas++;
    if (h_fail_meta) return 0;
    n = kind == 1 ? build_room((int)id, dst) : build_tree((int)id, dst);
    if (n > cap) return 0;
    return (XTWord)n;
}
int xt_hook_activate(XTWord room, XTWord tree)
{
    unsigned char rm[XT_ROOMMETA_MAX], tm[XT_TREEMETA_MAX];
    unsigned rn = 0, tn = 0;
    h_acts++;
    if (h_fail_act) return 1;
    if (room) { rn = build_room((int)room, rm); if (xt_room_meta_check(rm, rn)) return 1; }
    if (tree) { tn = build_tree((int)tree, tm); if (xt_tree_meta_check(tm, tn)) return 1; }
    if (room) xt_room_meta_set(rm, (XTWord)rn);
    if (tree) xt_tree_meta_set(tm, (XTWord)tn);
    return 0;
}
/* xt_pack.c's radio hold across disk work (qa3-09): no radio on the host */
void xt_mus_hold(void) { }
void xt_mus_owe(void) { }
int xt_art_have(XTWord kind, XTWord id) { (void)kind; (void)id; return 0; }   /* the stub activates atomically: no half-loaded scene */
void xt_dirty(XTInt x1, XTInt y1, XTInt x2, XTInt y2)
{
    if (h_dirty_n < 256) { h_dirty[h_dirty_n][0] = x1; h_dirty[h_dirty_n][1] = y1; h_dirty[h_dirty_n][2] = x2; h_dirty[h_dirty_n][3] = y2; }
    h_dirty_n++;
}
int xt_px_opaque(XTWord slot, XTInt x, XTInt y) { (void)x; (void)y; return (int)slot != h_opaque_off; }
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
static int h_noprog, h_prog_depth, h_prog_checks;
int xt_prog_enter(void) { h_prog_checks++; if (h_noprog) return XT_F_NEEDPROG; h_prog_depth++; return 0; }
void xt_prog_back(void) { h_prog_depth--; }
int xt_data_enter(void) { if (h_enter_fail) return -1; h_data_depth++; return 0; }
void xt_data_back(void) { h_data_depth--; }
static HU void dirty_clear(void) { h_dirty_n = 0; }
static HU int dirty_is(int i, int x1, int y1, int x2, int y2)
{
    return i < h_dirty_n && h_dirty[i][0] == x1 && h_dirty[i][1] == y1 && h_dirty[i][2] == x2 && h_dirty[i][3] == y2;
}

/* --------------------------------------------------------- state compare */
typedef struct {
    XTItem it[XT_ITEMS_MAX]; XTByte room, tree, anchor, fx, n; char name[XT_NAME_LEN]; XTWord rev, saved;
    unsigned char rmeta[8], tmeta[8];
} HState;
static HU void st_take(HState *s)
{
    memcpy(s->it, xt_item, sizeof(xt_item));
    s->room = xt_room; s->tree = xt_tree; s->anchor = xt_anchor; s->fx = xt_fx; s->n = xt_nitems;
    memcpy(s->name, xt_name, XT_NAME_LEN); s->rev = xt_rev; s->saved = xt_saved_rev;
    s->rmeta[0] = xt_rm_b(XT_RM_ID); s->tmeta[0] = xt_tm_b(XT_TM_ID);
}
/* everything but the revision counters */
static HU int st_same_scene(const HState *a, const HState *b)
{
    return !memcmp(a->it, b->it, sizeof(a->it)) && a->room == b->room && a->tree == b->tree &&
           a->anchor == b->anchor && a->fx == b->fx && a->n == b->n && !memcmp(a->name, b->name, XT_NAME_LEN) &&
           a->rmeta[0] == b->rmeta[0] && a->tmeta[0] == b->tmeta[0];
}
static HU int st_same(const HState *a, const HState *b) { return st_same_scene(a, b) && a->rev == b->rev && a->saved == b->saved; }

static HU void invariants(void)
{
    XTWord s, p, n = 0, below = 0;
    unsigned char seen[XT_ITEMS_MAX], buf[XT_SCENE_MAX];
    XTWord len;
    int prev = -1;
    memset(seen, 0, sizeof(seen));
    for (s = 0; s < XT_ITEMS_MAX; s++) if (xt_item[s].def) { n++; if (xt_rank(xt_item[s].attach) < 3) below++; }
    CHECK(xt_nitems == n);
    CHECK(xt_scene_nbelow() == below);
    for (p = 0; p < n; p++) {
        s = xt_scene_order(p);
        CHECK(s < XT_ITEMS_MAX && xt_item[s].def && !seen[s]);
        seen[s] = 1;
        if (prev >= 0) {
            int ra = xt_rank(xt_item[prev].attach), rb = xt_rank(xt_item[s].attach);
            CHECK(ra < rb || (ra == rb && (xt_item[prev].seq < xt_item[s].seq ||
                  (xt_item[prev].seq == xt_item[s].seq && prev < (int)s))));
        }
        prev = (int)s;
    }
    /* whatever the commands leave must still be a legal save image */
    len = xt_scene_encode(buf, sizeof(buf), 1);
    CHECK(len == 34 + 8 * n);
    CHECK(xt_scene_check(buf, len) == XT_E_OK);
}
#endif
