/* Host harness for the scene model, history and codec: the PRODUCTION
 * xt_scene.c / xt_undo.c / xt_codec.c under XT_HOST with 16-bit word types
 * and sanitizers. Tree 1 at anchor 0 of room 1 sits at room (176,204);
 * tree-local (x,y) is room (176+x, 204+y). */
#include <stddef.h>
#include "xt_hostlib.h"
#include "../xt_scene.c"
#include "../xt_undo.c"
#include "../xt_codec.c"

#define T1X 176
#define T1Y 204
static void fresh(int room, int tree, int anchor)
{
    h_fail_meta = h_fail_act = 0; h_opaque_off = -1; dirty_clear();
    xt_def_flush();
    CHECK(xt_scene_start((XTWord)room, (XTWord)tree, (XTWord)anchor) == 0);
    invariants();
}
static int place(int def, int x, int y, int var) { return xt_cmd_place((XTWord)def, (XTInt)x, (XTInt)y, (XTByte)var); }

static void test_record_layout(void)
{
    unsigned char r[8];
    CHECK(offsetof(XTItem, def) == 0 && offsetof(XTItem, var) == 1 && offsetof(XTItem, x) == 2 &&
          offsetof(XTItem, y) == 4 && offsetof(XTItem, attach) == 6 && offsetof(XTItem, seq) == 7);
    fresh(1, 1, 0);
    CHECK(place(25, 300, 100, 1) == 0);
    xt_item_pack(r, (XTWord)xt_last_slot);
    CHECK(r[0] == 25 && r[1] == 1 && r[2] == (300 & 255) && r[3] == (300 >> 8) && r[4] == 100 && r[5] == 0 && r[6] == XT_S_WALL && r[7] == 0);
}

static void test_defs_and_meta(void)
{
    unsigned char m[XT_TREEMETA_MAX];
    unsigned n;
    unsigned before;
    XTDef *d;
    fresh(1, 1, 0);
    d = xt_def(24); CHECK(d && d->id == 24 && d->nvar == 2 && (d->flags & XT_DF_UNIQUE) && d->w == 24 && d->py == 20);
    before = h_defrecs; (void)xt_def(24); CHECK(h_defrecs == before);     /* one-entry cache */
    CHECK(xt_def(99) == 0 && xt_def(0) == 0);
    before = h_defrecs;
    xt_def_flush(); (void)xt_def(24); CHECK(h_defrecs == before + 1);
    /* room and tree meta validation */
    n = build_room(1, m); CHECK(xt_room_meta_check(m, (XTWord)n) == 0);
    CHECK(xt_room_meta_check(m, (XTWord)(n - 1)) == XT_R_BADMETA);
    m[XT_RM_NANCHOR] = 4; CHECK(xt_room_meta_check(m, (XTWord)n) == XT_R_BADMETA);
    n = build_tree(1, m); CHECK(xt_tree_meta_check(m, (XTWord)n) == 0);
    CHECK(xt_tree_meta_check(m, (XTWord)(n - 1)) == XT_R_BADMETA);          /* a path runs off the end */
    m[XT_TM_W] = 100; CHECK(xt_tree_meta_check(m, (XTWord)n) == XT_R_BADMETA); /* not a multiple of 8 */
    /* geometry accessors */
    CHECK(xt_tree_x() == T1X && xt_tree_y() == T1Y);
    CHECK(xt_tree_base_x() == 224 && xt_tree_base_y() == 320);
    CHECK(xt_room_cell(30 / 8, 60 / 8) == 0 && xt_room_cell(200 / 8, 60 / 8) == 1 && xt_room_cell(10, 30) == 2);
    CHECK(xt_room_cell(-1, 0) == 0 && xt_room_cell(56, 0) == 0 && xt_room_cell(0, 42) == 0);
    CHECK(xt_tree_canopy(48, 56) && !xt_tree_canopy(2, 6) && !xt_tree_canopy(-1, 10) && !xt_tree_canopy(48, 110));
    CHECK(xt_tree_path(0) && xt_tree_path(2) && !xt_tree_path(3));
    fresh(1, 1, 1);                                  /* anchor 1: the tree shifts, rounded to 8 */
    CHECK(xt_tree_x() == 56 && xt_tree_y() == T1Y);
}

/* qa2-14: a wall / floor-back item wholly behind the tree is refused; partly outside is fine */
static void test_hidden(void)
{
    fresh(1, 1, 0);
    CHECK(!xt_place_test(27, T1X + 48, T1Y + 8) && xt_pt_reason == XT_R_HIDDEN);       /* 8x8 inside the tip's foliage */
    CHECK(xt_cmd_place(27, T1X + 48, T1Y + 8, 0) == XT_R_HIDDEN && xt_nitems == 0);
    CHECK(xt_place_test(27, T1X + 56, T1Y + 8) && xt_pt_attach == XT_S_WALL);           /* straddles the foliage edge */
    CHECK(xt_place_test(27, T1X + 48, T1Y - 4));                                        /* above the tree */
    CHECK(xt_place_test(32, T1X + 48, T1Y + 108));                                      /* the skirt snaps to the base: exempt */
    CHECK(xt_place_test(25, 300, 100));
    /* Change Tree: tree 4's foliage fills the corner the plaque sits in, so it no longer fits */
    CHECK(place(27, T1X + 4, T1Y + 4, 0) == 0 && place(25, 300, 100, 0) == 0 && xt_nitems == 2);
    CHECK(xt_stage_tree(4) == 0 && xt_stage_removed() == 1);
    CHECK(xt_cmd_set_tree(XT_TREE_REMAP) == 0 && xt_nitems == 1);
    invariants();
    CHECK(xt_undo() == 0 && xt_nitems == 2);
}

static void test_placement(void)
{
    int s;
    fresh(1, 1, 0);
    /* wall */
    CHECK(xt_place_test(25, 300, 100) && xt_pt_attach == XT_S_WALL && xt_pt_x == 300 && xt_pt_y == 100);
    CHECK(xt_pt_bx1 == 285 && xt_pt_by1 == 85 && xt_pt_bx2 == 314 && xt_pt_by2 == 114);
    CHECK(!xt_place_test(25, 40, 60) && xt_pt_reason == XT_R_NOWALL);        /* the window */
    CHECK(!xt_place_test(25, -4, 60) && xt_pt_reason == XT_R_EDGE);
    CHECK(!xt_place_test(25, 200, 400) && xt_pt_reason == XT_R_EDGE);
    CHECK(!xt_place_test(25, 100, 300) && xt_pt_reason == XT_R_NOWALL);     /* floor is not wall */
    /* floor, floorback, unknown def */
    CHECK(xt_place_test(20, 100, 300) && xt_pt_attach == XT_S_FLOOR);
    CHECK(!xt_place_test(20, 100, 100) && xt_pt_reason == XT_R_NOFLOOR);
    CHECK(xt_place_test(31, 120, 290) && xt_pt_attach == XT_S_FLOORBACK);
    CHECK(!xt_place_test(77, 0, 0) && xt_pt_reason == XT_R_NODEF);
    /* shelf: sitting items and hanging items snap to the line within 12 px */
    CHECK(xt_place_test(29, 200, 175) && xt_pt_attach == XT_S_SHELF && xt_pt_y == 180 && xt_pt_x == 200);
    CHECK(xt_place_test(29, 200, 192) && xt_pt_y == 180);
    CHECK(!xt_place_test(29, 200, 200) && xt_pt_reason == XT_R_SURFACE);     /* neither shelf nor floor */
    CHECK(xt_place_test(29, 200, 300) && xt_pt_attach == XT_S_FLOOR);        /* several surfaces: floor takes it */
    CHECK(!xt_place_test(29, 120, 180) && xt_pt_reason == XT_R_SURFACE);     /* left of the mantel: off its length */
    CHECK(xt_place_test(26, 200, 190) && xt_pt_attach == XT_S_SHELF && xt_pt_y == 180);
    CHECK(xt_place_test(26, 200, 120) && xt_pt_attach == XT_S_WALL);         /* stocking falls back to the wall */
    CHECK(xt_place_test(26, 50, 150 + 5) && xt_pt_attach == XT_S_SHELF && xt_pt_y == 150);   /* the sill */
    /* tree ornaments: foliage, above the stand */
    CHECK(xt_place_test(1, T1X + 48, T1Y + 56) && xt_pt_attach == XT_S_TREE && xt_pt_x == 48 && xt_pt_y == 56);
    CHECK(xt_pt_rx == T1X + 48 && xt_pt_ry == T1Y + 56);
    CHECK(xt_pt_bx1 == T1X + 44 && xt_pt_by1 == T1Y + 52 && xt_pt_bx2 == T1X + 51 && xt_pt_by2 == T1Y + 59);
    CHECK(!xt_place_test(1, T1X + 2, T1Y + 6) && xt_pt_reason == XT_R_NOTREE);
    /* off the foliage but within 12 px of a foliage cell centre: the hook snaps to that centre */
    CHECK(xt_place_test(1, T1X + 20, T1Y + 58) && xt_pt_x == 22 && xt_pt_y == 62 && xt_pt_rx == T1X + 22);
    CHECK(!xt_place_test(1, T1X + 4, T1Y + 58) && xt_pt_reason == XT_R_NOTREE);          /* 22 px away */
    CHECK(xt_place_test(1, T1X + 48, T1Y + 103) && xt_pt_y < 104);                       /* never onto the stand */
    CHECK(!xt_place_test(1, T1X + 48, T1Y + 110) && xt_pt_reason == XT_R_STAND);
    CHECK(!xt_place_test(1, T1X - 30, T1Y + 56) && xt_pt_reason == XT_R_NOTREE);
    /* toppers snap to a free anchor, nearest first, within 48 px */
    CHECK(xt_place_test(10, T1X + 48, T1Y + 6) && xt_pt_attach == (XT_S_TOPPER | 0) && xt_pt_x == 48 && xt_pt_y == 4);
    CHECK(!xt_place_test(10, 0, 0) && xt_pt_reason == XT_R_FAR);                      /* outside the tree box */
    CHECK(xt_place_test(10, T1X + 90, T1Y + 110) && xt_pt_x == 32 && xt_pt_y == 24);   /* anywhere inside it */
    /* qa1-08: a topper's region is the box grown by its own height (16) above and 16 px aside */
    CHECK(xt_place_test(10, T1X + 48, T1Y - 4) && xt_pt_x == 48 && xt_pt_y == 4);      /* just over the tip */
    CHECK(xt_place_test(10, T1X + 48, T1Y - 16) && xt_pt_x == 48 && xt_pt_y == 4);     /* the full height above */
    CHECK(!xt_place_test(10, T1X + 48, T1Y - 17) && xt_pt_reason == XT_R_FAR);
    CHECK(!xt_place_test(10, T1X + 48, T1Y - 60) && xt_pt_reason == XT_R_FAR);
    CHECK(xt_place_test(10, T1X + 111, T1Y + 60) && xt_pt_x == 48 && xt_pt_y == 4);   /* 16 px aside */
    CHECK(!xt_place_test(10, T1X + 112, T1Y + 60) && xt_pt_reason == XT_R_FAR);
    CHECK(!xt_place_test(10, T1X - 17, T1Y + 60) && xt_pt_reason == XT_R_FAR);
    CHECK(xt_cmd_place(10, T1X + 48, T1Y + 6, 0) == 0 && xt_item[xt_last_slot].attach == XT_S_TOPPER);
    CHECK(xt_place_test(10, T1X + 48, T1Y + 6) && xt_pt_attach == (XT_S_TOPPER | 0x10) && xt_pt_x == 32 && xt_pt_y == 24);
    CHECK(xt_cmd_place(10, T1X + 48, T1Y + 6, 1) == 0);
    CHECK(!xt_place_test(10, T1X + 48, T1Y + 6) && xt_pt_reason == XT_R_NOANCHOR);
    /* garlands and light strings snap to the nearest free path */
    CHECK(xt_place_test(13, T1X + 48, T1Y + 72) && xt_pt_attach == XT_S_DRAPE && xt_pt_x == 24 && xt_pt_y == 60);
    CHECK(xt_cmd_place(13, T1X + 48, T1Y + 72, 0) == 0);
    CHECK(xt_place_test(13, T1X + 48, T1Y + 72) && xt_pt_attach == (XT_S_DRAPE | 0x10) && xt_pt_x == 16 && xt_pt_y == 88);
    CHECK(xt_cmd_place(13, T1X + 48, T1Y + 72, 2) == 0);
    CHECK(!xt_place_test(13, T1X + 48, T1Y + 72) && xt_pt_reason == XT_R_NOPATH);
    CHECK(!xt_place_test(15, 0, 0) && xt_pt_reason == XT_R_FAR);
    CHECK(xt_place_test(15, T1X + 48, T1Y + 52) && xt_pt_attach == XT_S_STRING && xt_pt_x == 30 && xt_pt_y == 40);
    /* path bounds: the box of the points grown by the sprite (6x6, pivot 3,3) */
    CHECK(xt_cmd_place(15, T1X + 48, T1Y + 52, 3) == 0);
    xt_bounds_item((XTWord)xt_last_slot);
    CHECK(xt_bx1 == T1X + 30 - 2 && xt_bx2 == T1X + 66 + 4 - 1 - 2 && xt_by1 == T1Y + 40 - 2 && xt_by2 == T1Y + 52 + 4 - 1 - 2);
    CHECK(!xt_place_test(15, T1X + 48, T1Y + 52) && xt_pt_reason == XT_R_NOPATH);
    /* the skirt snaps to the tree base wherever the cursor is */
    CHECK(xt_place_test(32, 5, 5) && xt_pt_attach == XT_S_FLOORBACK && xt_pt_rx == 224 && xt_pt_ry == 320);
    /* unique cat, the geometry still shows */
    CHECK(xt_cmd_place(24, 100, 300, 1) == 0);
    s = xt_last_slot;
    CHECK(!xt_place_test(24, 300, 300) && xt_pt_reason == XT_R_UNIQUE && xt_pt_x == 300);
    CHECK(xt_place_test_ex(24, 300, 300, s));                      /* moving the cat itself is fine */
    CHECK(xt_cmd_place(24, 300, 300, 0) == XT_R_UNIQUE);
    CHECK(xt_cmd_remove((XTWord)s) == 0 && xt_cmd_place(24, 300, 300, 0) == 0);
    invariants();
    /* no scene: refused cleanly */
    xt_room = 0; xt_tree = 0;
    CHECK(!xt_place_test(25, 300, 100) && xt_pt_reason == XT_R_NOSCENE);
    CHECK(xt_cmd_place(25, 300, 100, 0) == XT_R_NOSCENE);
    fresh(1, 1, 0);
}

static void test_limit(void)
{
    int i, r;
    HState a, b;
    fresh(1, 1, 0);
    for (i = 0; i < XT_ITEMS_MAX; i++) CHECK(place(20, 4 + 3 * i, 300, i % 6) == 0);
    CHECK(xt_nitems == XT_ITEMS_MAX);
    CHECK(xt_undo_count() == XT_UNDO_MAX);                         /* the ring holds 24 */
    st_take(&a);
    r = place(20, 200, 300, 0);
    CHECK(r == XT_R_FULL && xt_pt_reason == XT_R_FULL && xt_pt_rx == 200);
    st_take(&b); CHECK(st_same(&a, &b));
    CHECK(!xt_place_test(20, 200, 300) && xt_pt_reason == XT_R_FULL);
    CHECK(xt_cmd_remove(5) == 0 && place(20, 200, 300, 0) == 0);    /* a slot frees up */
    invariants();
    /* a full scene round-trips through the codec */
    {
        unsigned char buf[XT_SCENE_MAX];
        XTWord len = xt_scene_encode(buf, sizeof(buf), 9);
        CHECK(len == XT_SCENE_MAX && xt_scene_check(buf, len) == 0);
    }
}

static void test_commands_and_dirty(void)
{
    HState a, b;
    int s, g;
    fresh(1, 1, 0);
    /* place: one dirty rectangle, the new bounds */
    dirty_clear();
    CHECK(place(25, 300, 100, 1) == 0);
    s = xt_last_slot;
    CHECK(h_dirty_n == 1 && dirty_is(0, 285, 85, 314, 114));
    CHECK(xt_item[s].def == 25 && xt_item[s].var == 1 && xt_item[s].x == 300 && xt_item[s].y == 100);
    CHECK(place(25, 300, 100, 2) == XT_R_NOVARIANT);
    /* move: old and new bounds, one step */
    dirty_clear();
    CHECK(xt_undo_count() == 1);
    CHECK(xt_cmd_move((XTWord)s, 340, 110) == 0);
    CHECK(h_dirty_n == 2 && dirty_is(0, 285, 85, 314, 114) && dirty_is(1, 325, 95, 354, 124));
    CHECK(xt_undo_count() == 2 && xt_item[s].x == 340);
    /* a no-op reports nothing and records nothing */
    dirty_clear(); st_take(&a);
    CHECK(xt_cmd_move((XTWord)s, 340, 110) == XT_R_NOOP);
    CHECK(xt_cmd_recolour((XTWord)s, 1) == XT_R_NOOP);
    CHECK(xt_cmd_effects(0) == XT_R_NOOP && xt_cmd_anchor(0) == XT_R_NOOP);
    CHECK(h_dirty_n == 0 && xt_undo_count() == 2);
    st_take(&b); CHECK(st_same(&a, &b));
    /* an invalid move changes nothing */
    CHECK(xt_cmd_move((XTWord)s, 40, 60) == XT_R_NOWALL && h_dirty_n == 0);
    st_take(&b); CHECK(st_same(&a, &b));
    /* recolour and cycle */
    CHECK(xt_cmd_recolour((XTWord)s, 0) == 0 && xt_item[s].var == 0 && h_dirty_n == 1);
    CHECK(xt_cmd_cycle((XTWord)s) == 0 && xt_item[s].var == 1);
    CHECK(xt_cmd_cycle((XTWord)s) == 0 && xt_item[s].var == 0);            /* wraps */
    CHECK(xt_cmd_recolour((XTWord)s, 2) == XT_R_NOVARIANT);
    CHECK(xt_cmd_recolour(100, 0) == XT_R_BADIDX);
    /* remove */
    dirty_clear();
    CHECK(xt_cmd_remove((XTWord)s) == 0 && !xt_item[s].def && h_dirty_n == 1 && dirty_is(0, 325, 95, 354, 124));
    CHECK(xt_cmd_remove((XTWord)s) == XT_R_BADIDX);
    /* each is one undo step: undo them all, redo them all, same bytes */
    st_take(&a);
    while (xt_undo() == 0) invariants();
    CHECK(xt_nitems == 0 && xt_undo_count() == 0 && xt_redo_count() == 6);
    CHECK(xt_undo() == XT_R_NOTHING);
    while (xt_redo() == 0) invariants();
    st_take(&b); CHECK(st_same_scene(&a, &b));
    CHECK(xt_redo() == XT_R_NOTHING);
    /* undo reports the bounds it repaints */
    CHECK(place(25, 300, 100, 0) == 0); s = xt_last_slot;
    dirty_clear();
    CHECK(xt_undo() == 0 && h_dirty_n == 1 && dirty_is(0, 285, 85, 314, 114));
    dirty_clear();
    CHECK(xt_redo() == 0 && h_dirty_n == 1 && dirty_is(0, 285, 85, 314, 114));
    /* effects: fire needs a heat source, undoable, never unsaves the scene */
    fresh(1, 1, 0);
    CHECK(xt_cmd_effects(XT_FX_FIRE | XT_FX_SNOW | (XT_LIGHTS_TWINKLE << 2)) == 0);
    CHECK(xt_fx == (XT_FX_FIRE | XT_FX_SNOW | 8) && xt_scene_dirty());
    CHECK(xt_cmd_effects(0xC) == XT_R_BADFX && xt_cmd_effects(0x10) == XT_R_BADFX);
    dirty_clear();
    CHECK(xt_cmd_effects(XT_FX_SNOW) == 0 && h_dirty_n == 1 && dirty_is(0, 176, 176, 239, 223));   /* fire out: its opening */
    CHECK(xt_undo() == 0 && xt_fx == (XT_FX_FIRE | XT_FX_SNOW | 8) && xt_scene_dirty());
    g = xt_cmd_place(15, T1X + 48, T1Y + 52, 0); CHECK(g == 0);
    dirty_clear();
    CHECK(xt_cmd_effects(4) == 0 && h_dirty_n == 3 && dirty_is(0, 176, 176, 239, 223) && dirty_is(1, 16, 40, 79, 139));  /* fire, snow, the string */
    fresh(2, 1, 0);
    CHECK(xt_cmd_effects(XT_FX_FIRE) == XT_R_NOHEAT && xt_fx == 0);
    CHECK(xt_cmd_effects(XT_FX_SNOW) == 0);                                 /* snow anywhere */
    /* anchor command moves the tree and what is bound to it, one step, undoable */
    fresh(1, 1, 0);
    CHECK(place(32, 5, 5, 0) == 0); s = xt_last_slot;
    CHECK(place(1, T1X + 48, T1Y + 56, 0) == 0); g = xt_last_slot;
    xt_bounds_item((XTWord)s); CHECK(xt_bx1 == 224 - 50 && xt_by2 == 320 + 12 - 1 - 0 && xt_by1 == 320 - 12);
    CHECK(xt_cmd_anchor(1) == 0 && xt_anchor == 1);
    xt_bounds_item((XTWord)s); CHECK(xt_bx1 == 56 + 48 - 50);              /* the skirt followed (tree x 56) */
    xt_bounds_item((XTWord)g); CHECK(xt_bx1 == 56 + 44);
    CHECK(xt_cmd_anchor(3) == XT_R_BADARG && xt_cmd_anchor(2) == 0);
    CHECK(xt_undo() == 0 && xt_undo() == 0 && xt_anchor == 0);
    invariants();
}

static void test_undo_rules(void)
{
    int i;
    HState a, b, c;
    fresh(1, 1, 0);
    /* a new command after an undo drops the redo tail */
    CHECK(place(20, 100, 300, 0) == 0 && place(20, 150, 300, 0) == 0);
    CHECK(xt_undo() == 0 && xt_redo_count() == 1);
    CHECK(place(20, 200, 300, 0) == 0);
    CHECK(xt_redo_count() == 0 && xt_redo() == XT_R_NOTHING && xt_nitems == 2);
    CHECK(xt_undo_count() == 2);                                         /* A and C: the undone B is gone for good */
    CHECK(xt_undo() == 0 && xt_nitems == 1 && xt_undo() == 0 && xt_nitems == 0 && xt_undo() == XT_R_NOTHING);
    CHECK(xt_redo() == 0 && xt_redo() == 0 && xt_nitems == 2 && xt_item[xt_scene_order(1)].x == 200);
    /* more than 24 commands: only the newest 24 are undoable */
    fresh(1, 1, 0);
    for (i = 0; i < 30; i++) CHECK(place(20, 4 + 10 * i, 300, 0) == 0);
    CHECK(xt_undo_count() == XT_UNDO_MAX);
    for (i = 0; i < XT_UNDO_MAX; i++) CHECK(xt_undo() == 0);
    CHECK(xt_undo() == XT_R_NOTHING && xt_nitems == 6);
    for (i = 0; i < XT_UNDO_MAX; i++) CHECK(xt_redo() == 0);
    CHECK(xt_nitems == 30);
    invariants();
    /* clear is one undo step, backed by the snapshot */
    fresh(1, 1, 0);
    CHECK(place(20, 100, 300, 0) == 0 && place(25, 300, 100, 0) == 0);
    CHECK(xt_cmd_effects(XT_FX_SNOW | XT_FX_FIRE) == 0);
    st_take(&a);
    dirty_clear();
    CHECK(xt_cmd_clear() == 0 && xt_nitems == 0 && xt_fx == 0 && xt_room == 1 && xt_tree == 1);
    CHECK(h_dirty_n >= 1 && dirty_is(0, 0, 0, 447, 335));
    CHECK(xt_cmd_clear() == XT_R_NOOP);                                  /* already clear */
    CHECK(xt_undo() == 0); st_take(&b); CHECK(st_same_scene(&a, &b));
    CHECK(xt_redo() == 0 && xt_nitems == 0 && xt_fx == 0);
    CHECK(xt_undo() == 0); st_take(&b); CHECK(st_same_scene(&a, &b));
    /* a second whole-scene command overwrites the snapshot: what only it made
     * undoable is dropped, what came after the first one is not */
    fresh(1, 1, 0);
    CHECK(place(20, 100, 300, 0) == 0);
    CHECK(xt_cmd_clear() == 0);                                          /* CLR1 */
    CHECK(place(20, 150, 300, 0) == 0);                                  /* X */
    st_take(&a);
    CHECK(xt_cmd_clear() == 0);                                          /* CLR2: CLR1 and before are gone */
    CHECK(xt_undo_count() == 2);
    CHECK(xt_undo() == 0); st_take(&b); CHECK(st_same_scene(&a, &b));    /* undo CLR2 */
    CHECK(xt_undo() == 0 && xt_nitems == 0);                             /* undo X */
    CHECK(xt_undo() == XT_R_NOTHING);                                    /* CLR1 can no longer be undone */
    CHECK(xt_redo() == 0 && xt_redo() == 0 && xt_nitems == 0);           /* X then CLR2 again */
    /* a clear that is undone and then followed by a new command: no stale redo */
    fresh(1, 1, 0);
    CHECK(place(20, 100, 300, 0) == 0 && xt_cmd_clear() == 0 && xt_undo() == 0);
    st_take(&c);
    CHECK(place(20, 160, 300, 0) == 0 && xt_redo() == XT_R_NOTHING && xt_nitems == 2);
    CHECK(xt_cmd_clear() == 0 && xt_undo() == 0 && xt_nitems == 2);
    invariants();
}

static void test_order(void)
{
    int a, b, c, i;
    HState s0, s1;
    fresh(1, 1, 0);
    CHECK(place(20, 100, 300, 0) == 0); a = xt_last_slot;
    CHECK(place(20, 110, 300, 1) == 0); b = xt_last_slot;
    CHECK(place(20, 120, 300, 2) == 0); c = xt_last_slot;
    CHECK(xt_scene_order(0) == (XTWord)a && xt_scene_order(2) == (XTWord)c);
    CHECK(xt_cmd_order((XTWord)a, XT_ORD_FRONT) == 0 && xt_scene_order(2) == (XTWord)a);
    CHECK(xt_cmd_order((XTWord)a, XT_ORD_FRONT) == XT_R_NOOP);
    CHECK(xt_cmd_order((XTWord)c, XT_ORD_BACK) == 0 && xt_scene_order(0) == (XTWord)c);
    CHECK(xt_cmd_order((XTWord)c, XT_ORD_BACK) == XT_R_NOOP);
    invariants();
    /* order now c b a; one step up and down swaps neighbours */
    CHECK(xt_cmd_order((XTWord)c, XT_ORD_UP) == 0 && xt_scene_order(0) == (XTWord)b && xt_scene_order(1) == (XTWord)c);
    CHECK(xt_cmd_order((XTWord)a, XT_ORD_UP) == XT_R_NOOP);
    CHECK(xt_cmd_order((XTWord)b, XT_ORD_DOWN) == XT_R_NOOP);
    CHECK(xt_cmd_order((XTWord)a, XT_ORD_DOWN) == 0 && xt_scene_order(1) == (XTWord)a && xt_scene_order(2) == (XTWord)c);
    CHECK(xt_cmd_order((XTWord)a, 9) == XT_R_BADARG);
    invariants();
    for (i = 0; i < 6; i++) CHECK(xt_undo() == 0);
    CHECK(xt_nitems == 0 || xt_scene_order(0) == (XTWord)a);              /* undone back to place order */
    fresh(1, 1, 0);
    /* different layers never reorder across each other */
    CHECK(place(31, 120, 290, 0) == 0); a = xt_last_slot;                 /* rug: floor-back */
    CHECK(place(20, 110, 300, 0) == 0); b = xt_last_slot;                 /* gift: floor */
    CHECK(xt_cmd_order((XTWord)a, XT_ORD_FRONT) == XT_R_NOOP);            /* alone in its layer */
    CHECK(xt_cmd_order((XTWord)b, XT_ORD_BACK) == XT_R_NOOP);
    CHECK(xt_scene_order(0) == (XTWord)a && xt_scene_nbelow() == 1);
    CHECK(xt_item_layer((XTWord)a) == XT_L_FLOORBACK && xt_item_layer((XTWord)b) == XT_L_FLOOR);
    /* the seq field is spent: a renumber under a snapshot, still ONE undo step */
    fresh(1, 1, 0);
    CHECK(place(20, 100, 300, 0) == 0 && place(20, 110, 300, 0) == 0 && place(20, 120, 300, 0) == 0);
    xt_item[xt_scene_order(2)].seq = 255;                                  /* push the top item to the limit */
    xt_item[xt_scene_order(1)].seq = 200;
    xt_order_rebuild();
    st_take(&s0);
    CHECK(place(20, 130, 300, 0) == 0);
    c = xt_last_slot;
    CHECK(xt_scene_order(3) == (XTWord)c && xt_item[c].seq < 255);
    for (i = 1; i < 4; i++) CHECK(xt_item[xt_scene_order((XTWord)i)].seq > xt_item[xt_scene_order((XTWord)(i - 1))].seq);
    invariants();
    CHECK(xt_undo() == 0); st_take(&s1);
    CHECK(st_same_scene(&s0, &s1));                                        /* the old seq values are back */
    CHECK(xt_item[xt_scene_order(2)].seq == 255);
    CHECK(xt_cmd_order((XTWord)xt_scene_order(0), XT_ORD_BACK) == XT_R_NOOP);
    CHECK(xt_redo() == 0 && xt_nitems == 4);
    /* send to back when the bottom seq is 0 renumbers too */
    fresh(1, 1, 0);
    CHECK(place(20, 100, 300, 0) == 0 && place(20, 110, 300, 0) == 0);
    a = xt_scene_order(0); b = xt_scene_order(1);
    xt_item[a].seq = 0; xt_item[b].seq = 5; xt_order_rebuild();
    st_take(&s0);
    CHECK(xt_cmd_order((XTWord)b, XT_ORD_BACK) == 0 && xt_scene_order(0) == (XTWord)b);
    invariants();
    CHECK(xt_undo() == 0); st_take(&s1); CHECK(st_same_scene(&s0, &s1));
}

static void test_hit(void)
{
    int a, b;
    fresh(1, 1, 0);
    CHECK(place(20, 100, 300, 0) == 0); a = xt_last_slot;
    CHECK(place(20, 110, 300, 0) == 0); b = xt_last_slot;
    CHECK(xt_hit(105, 290) == b);                                         /* topmost of the overlap */
    CHECK(xt_hit(90, 290) == a);                                          /* only the first reaches here */
    h_opaque_off = b;                                                      /* b is transparent at that pixel */
    CHECK(xt_hit(105, 290) == a);
    h_opaque_off = -1;
    CHECK(xt_hit(300, 50) == -1 && xt_hit(0, 0) == -1);
    CHECK(xt_cmd_order((XTWord)a, XT_ORD_FRONT) == 0 && xt_hit(105, 290) == a);
    /* items bound to the tree are hit through the tree's position */
    CHECK(place(1, T1X + 48, T1Y + 56, 0) == 0);
    CHECK(xt_hit(T1X + 48, T1Y + 56) == xt_last_slot);
}

/* --------------------------------------------------------------- tree change */
static void fill_tree_scene(void)
{
    fresh(1, 1, 0);
    CHECK(place(1, T1X + 48, T1Y + 56, 0) == 0);        /* ornaments across the canopy */
    CHECK(place(4, T1X + 20, T1Y + 80, 1) == 0);
    CHECK(place(1, T1X + 72, T1Y + 90, 3) == 0);
    CHECK(place(1, T1X + 48, T1Y + 12, 2) == 0);
    CHECK(place(10, T1X + 48, T1Y + 6, 0) == 0);        /* topper 0 */
    CHECK(place(10, T1X + 48, T1Y + 6, 1) == 0);        /* topper 1 */
    CHECK(place(13, T1X + 48, T1Y + 72, 0) == 0);       /* drape 0 */
    CHECK(place(13, T1X + 48, T1Y + 72, 1) == 0);       /* drape 1 */
    CHECK(place(15, T1X + 48, T1Y + 52, 0) == 0);       /* string 0 */
    CHECK(place(32, 5, 5, 0) == 0);                     /* skirt */
    CHECK(place(20, 100, 300, 0) == 0);                 /* a gift */
    CHECK(place(25, 300, 100, 0) == 0);                 /* a wreath */
}

static void test_set_tree(void)
{
    HState a, b, c;
    XTWord total, removed, s;
    int ntree, nsk;
    fill_tree_scene();
    st_take(&a);
    /* staging and cancelling change nothing */
    CHECK(xt_stage_tree(2) == 0);
    total = xt_stage_total(); removed = xt_stage_removed();
    CHECK(total == 9);                                  /* 4 ornaments + 2 toppers + 2 drapes + 1 string */
    CHECK(removed >= 3);                                /* topper 1, drape 1 and the string cannot attach */
    xt_stage_cancel();
    st_take(&b); CHECK(st_same(&a, &b) && xt_scr_kind == 0);
    CHECK(xt_cmd_set_tree(XT_TREE_REMAP) == XT_R_NOSTAGE);
    /* a failed activation changes nothing, the stage survives for a retry */
    CHECK(xt_stage_tree(2) == 0);
    h_fail_act = 1;
    CHECK(xt_cmd_set_tree(XT_TREE_REMAP) == XT_R_NOMEDIA);
    h_fail_act = 0;
    st_take(&b); CHECK(st_same(&a, &b) && xt_scr_kind == 2 && xt_undo_count() == 12);
    /* a meta that cannot be read stages nothing */
    h_fail_meta = 1; CHECK(xt_stage_tree(2) == XT_R_NOMEDIA && xt_scr_kind == 0); h_fail_meta = 0;
    CHECK(xt_stage_tree(17) == XT_R_BADARG);
    /* remap */
    CHECK(xt_stage_tree(2) == 0);
    removed = xt_stage_removed();
    dirty_clear();
    CHECK(xt_cmd_set_tree(XT_TREE_REMAP) == 0);
    CHECK(xt_tree == 2 && xt_tm_b(XT_TM_ID) == 2 && xt_scr_kind == 0 && h_dirty_n >= 1);
    CHECK(xt_nitems == (XTByte)(12 - removed));         /* the stage's count was exact */
    ntree = 0; nsk = 0;
    for (s = 0; s < XT_ITEMS_MAX; s++) {
        if (!xt_item[s].def) continue;
        if ((xt_item[s].attach & 7) == XT_S_TREE) {
            CHECK(xt_tree_canopy((XTInt)xt_item[s].x, (XTInt)xt_item[s].y));
            CHECK((XTInt)xt_item[s].y < (XTInt)xt_tm_w(XT_TM_STANDY));
        }
        if ((xt_item[s].attach & 7) == XT_S_TOPPER) CHECK((xt_item[s].attach >> 4) == 0);
        if ((xt_item[s].attach & 7) == XT_S_DRAPE) { CHECK((xt_item[s].attach >> 4) == 0); ntree++; }
        CHECK((xt_item[s].attach & 7) != XT_S_STRING);                  /* tree 2 has no light path */
        if (xt_item[s].def == 32) nsk++;
    }
    CHECK(ntree == 1 && nsk == 1);                       /* one drape kept, the skirt followed the tree */
    invariants();
    CHECK(xt_undo_count() == 13);
    CHECK(xt_undo() == 0);
    st_take(&b); CHECK(st_same_scene(&a, &b) && xt_tm_b(XT_TM_ID) == 1);
    st_take(&c);
    CHECK(xt_redo() == 0 && xt_tree == 2 && xt_nitems == (XTByte)(12 - removed));
    CHECK(xt_undo() == 0); st_take(&b); CHECK(st_same_scene(&c, &b));
    /* undo of a tree change that cannot reload its tree leaves the scene as it was */
    CHECK(xt_redo() == 0); st_take(&c);
    h_fail_act = 1; CHECK(xt_undo() == XT_R_NOMEDIA); h_fail_act = 0;
    st_take(&b); CHECK(st_same(&c, &b));
    CHECK(xt_undo() == 0);
    /* reset removes every tree decoration and keeps the skirt, the gift and the wreath */
    CHECK(xt_stage_tree(3) == 0 && xt_stage_total() == 9);
    CHECK(xt_cmd_set_tree(XT_TREE_RESET) == 0 && xt_tree == 3);
    CHECK(xt_nitems == 3);
    for (s = 0; s < XT_ITEMS_MAX; s++) if (xt_item[s].def) CHECK((xt_item[s].attach & 7) < XT_S_TREE);
    CHECK(xt_undo() == 0); st_take(&b); CHECK(st_same_scene(&a, &b));
    /* the same tree is a no-op */
    CHECK(xt_stage_tree(1) == 0 && xt_cmd_set_tree(XT_TREE_REMAP) == XT_R_NOOP && xt_scr_kind == 0);
    /* a sparse tree: ornaments move to the nearest foliage cell within 16 px or go */
    CHECK(xt_stage_tree(3) == 0);
    removed = xt_stage_removed();
    CHECK(xt_cmd_set_tree(XT_TREE_REMAP) == 0);
    for (s = 0; s < XT_ITEMS_MAX; s++)
        if (xt_item[s].def && (xt_item[s].attach & 7) == XT_S_TREE)
            CHECK(xt_tree_canopy((XTInt)xt_item[s].x, (XTInt)xt_item[s].y));
    CHECK(removed <= 9);
    invariants();
    /* a tree whose foliage is one far corner: what cannot reach it within 16 px is removed, never left floating */
    CHECK(xt_cmd_set_tree(XT_TREE_RESET) == XT_R_NOSTAGE);
    fill_tree_scene();
    CHECK(xt_stage_tree(4) == 0);
    removed = xt_stage_removed();
    CHECK(removed >= 1 && removed <= 4);                 /* toppers and paths fit; ornaments that land in the hole go */
    CHECK(xt_cmd_set_tree(XT_TREE_REMAP) == 0);
    CHECK(xt_nitems == (XTByte)(12 - removed));
    for (s = 0; s < XT_ITEMS_MAX; s++)
        if (xt_item[s].def && (xt_item[s].attach & 7) == XT_S_TREE) {
            CHECK(xt_tree_canopy((XTInt)xt_item[s].x, (XTInt)xt_item[s].y));
            CHECK((xt_item[s].x < 8 && xt_item[s].y < 8) || (xt_item[s].x >= 88 && xt_item[s].y >= 96));
        }
    invariants();
    /* the scene is still a valid save image and loads back identically */
    {
        unsigned char buf[XT_SCENE_MAX];
        XTWord len = xt_scene_encode(buf, sizeof(buf), 3);
        CHECK(xt_scene_check(buf, len) == 0);
    }
}

static void test_set_room(void)
{
    HState a, b, c;
    XTWord s;
    int removed;
    fresh(1, 1, 0);
    CHECK(place(25, 300, 100, 0) == 0);                 /* wreath, wall y 100: wall in room 2 too */
    CHECK(place(29, 200, 175, 0) == 0);                 /* candles on the mantel: room 2 has none */
    CHECK(place(26, 200, 190, 0) == 0);                 /* stocking on the mantel */
    CHECK(place(20, 100, 300, 0) == 0);                 /* gift on the floor */
    CHECK(place(31, 120, 290, 0) == 0);                 /* rug */
    CHECK(place(1, T1X + 48, T1Y + 56, 0) == 0);        /* an ornament: travels with the tree */
    CHECK(place(32, 5, 5, 0) == 0);                     /* skirt: snaps to the tree */
    CHECK(xt_cmd_effects(XT_FX_FIRE | XT_FX_SNOW) == 0);
    st_take(&a);
    CHECK(xt_stage_room(2) == 0);
    CHECK(xt_stage_total() == 5 && xt_stage_removed() == 2);   /* candles and stocking */
    xt_stage_cancel(); st_take(&b); CHECK(st_same(&a, &b));
    h_fail_act = 1; CHECK(xt_stage_room(2) == 0 && xt_cmd_set_room(XT_ROOM_KEEP, 0) == XT_R_NOMEDIA); h_fail_act = 0;
    st_take(&b); CHECK(st_same(&a, &b));
    removed = (int)xt_stage_removed();
    dirty_clear();
    CHECK(xt_cmd_set_room(XT_ROOM_KEEP, 2) == 0);                 /* anchor 2 does not exist there: clamps to 0 */
    CHECK(xt_room == 2 && xt_rm_b(XT_RM_ID) == 2 && xt_anchor == 0);
    CHECK(xt_nitems == 7 - removed);
    CHECK((xt_fx & XT_FX_FIRE) == 0 && (xt_fx & XT_FX_SNOW));     /* no fireplace here */
    CHECK(h_dirty_n >= 1 && dirty_is(0, 0, 0, 447, 335));
    for (s = 0; s < XT_ITEMS_MAX; s++) if (xt_item[s].def) {
        CHECK(xt_item[s].def != 29 && xt_item[s].def != 26);
        if ((xt_item[s].attach & 7) == XT_S_WALL) CHECK(xt_room_cell((XTInt)(xt_item[s].x >> 3), (XTInt)(xt_item[s].y >> 3)) == 1);
    }
    invariants();
    st_take(&c);
    CHECK(xt_undo() == 0); st_take(&b);
    CHECK(st_same_scene(&a, &b) && xt_rm_b(XT_RM_ID) == 1 && xt_rm_b(XT_RM_FLAGS) == 1);
    CHECK(xt_redo() == 0); st_take(&b); CHECK(st_same_scene(&c, &b));
    CHECK(xt_undo() == 0);
    /* start bare: every room item goes, the tree and what is on it stay */
    CHECK(xt_stage_room(3) == 0 && xt_cmd_set_room(XT_ROOM_BARE, 1) == 0);
    CHECK(xt_room == 3 && xt_anchor == 1);
    for (s = 0; s < XT_ITEMS_MAX; s++) if (xt_item[s].def) CHECK((xt_item[s].attach & 7) >= XT_S_TREE || xt_item[s].def == 32);
    CHECK(xt_nitems == 2 && (xt_fx & XT_FX_FIRE));                /* room 3 is a stove: fire stays */
    invariants();
    CHECK(xt_undo() == 0); st_take(&b); CHECK(st_same_scene(&a, &b));
    /* the same room is a no-op; a missing room is refused with the scene intact */
    CHECK(xt_stage_room(1) == 0 && xt_cmd_set_room(XT_ROOM_KEEP, 0) == XT_R_NOOP);
    h_fail_meta = 1; CHECK(xt_stage_room(3) == XT_R_NOMEDIA); h_fail_meta = 0;
    st_take(&b); CHECK(st_same(&a, &b) || st_same_scene(&a, &b));
    /* the staging area is shared: a prompt in flight blocks nothing here but is replaced by the next */
    CHECK(xt_stage_room(2) == 0 && xt_scr_id == 2 && xt_stage_tree(2) == 0 && xt_scr_kind == 2);
    CHECK(xt_cmd_set_room(XT_ROOM_KEEP, 0) == XT_R_NOSTAGE);
    xt_stage_cancel();
}

static void test_revision(void)
{
    HState a;
    fresh(1, 1, 0);
    CHECK(!xt_scene_dirty());
    CHECK(xt_place_test(25, 300, 100) && !xt_scene_dirty());              /* a preview is not a command */
    CHECK(place(25, 300, 100, 0) == 0 && xt_scene_dirty());
    xt_scene_mark_saved(); CHECK(!xt_scene_dirty());
    CHECK(xt_cmd_effects(XT_FX_SNOW) == 0 && xt_scene_dirty());            /* an effect switch unsaves */
    xt_scene_mark_saved();
    CHECK(xt_cmd_effects(XT_FX_FIRE | XT_FX_SNOW | 4) == 0 && xt_scene_dirty());
    xt_scene_mark_saved(); CHECK(!xt_scene_dirty());
    CHECK(xt_undo() == 0 && xt_scene_dirty());                              /* so does undoing one */
    CHECK(xt_undo() == 0 && xt_undo() == 0 && xt_scene_dirty());
    CHECK(xt_redo() == 0);
    xt_scene_mark_saved(); st_take(&a);
    xt_item[0].seq = xt_item[0].seq; CHECK(!xt_scene_dirty());
    CHECK(xt_cmd_recolour(0, 1) == 0 && xt_scene_dirty());
    xt_scene_mark_saved();
    CHECK(xt_cmd_clear() == 0 && xt_scene_dirty());
    xt_scene_mark_saved(); CHECK(xt_undo() == 0 && xt_scene_dirty());
    xt_name_set("A very long scene name that overflows");
    CHECK(strlen(xt_name) == 15 && xt_name[15] == 0);
    xt_name_set("Tab\there"); CHECK(strcmp(xt_name, "Tab?here") == 0);
    xt_rev = 65535; xt_saved_rev = 65535; CHECK(place(25, 300, 100, 0) == 0 && xt_scene_dirty() && xt_rev == 0);
}

/* --------------------------------------------------------------------- codec */
static unsigned char img[XT_SCENE_MAX], bad[XT_SCENE_MAX];
static void reseal(unsigned char *b, XTWord len) { put16(b + len - 2, xt_fletcher16(b, (XTWord)(len - 2))); }

static void test_codec(void)
{
    XTWord len, i, k, len2;
    HState a, b;
    unsigned char img2[XT_SCENE_MAX];
    int r;
    fill_tree_scene();
    CHECK(xt_cmd_remove(3) == 0);                        /* leave a hole: images are compact */
    xt_name_set("Christmas Eve");
    xt_item[0].seq = xt_item[0].seq;
    len = xt_scene_encode(img, sizeof(img), 7);
    CHECK(len == 34 + 8 * 11 && img[0] == 'X' && img[3] == '1' && xt_rd16(img + 4) == 1 && xt_rd16(img + 6) == len);
    CHECK(xt_rd16(img + 8) == 7 && img[10] == 1 && img[11] == 1 && img[12] == 0 && img[30] == 11);
    CHECK(xt_rd16(img + len - 2) == xt_fletcher16(img, (XTWord)(len - 2)));
    CHECK(xt_scene_encode(img2, len - 1, 7) == 0);                         /* a short buffer is refused */
    CHECK(xt_scene_check(img, len) == 0);
    /* round trip: apply into a different scene and encode again, byte for byte */
    fresh(2, 2, 0);
    CHECK(xt_scene_apply(img, len) == 0);
    CHECK(xt_room == 1 && xt_tree == 1 && xt_nitems == 11 && strcmp(xt_name, "Christmas Eve") == 0);
    CHECK(xt_rm_b(XT_RM_ID) == 1 && xt_tm_b(XT_TM_ID) == 1 && !xt_scene_dirty() && xt_undo_count() == 0);
    len2 = xt_scene_encode(img2, sizeof(img2), 7);
    CHECK(len2 == len);
    for (i = 0; i < 11; i++)                                                 /* same items, same order; only seq is made dense */
        CHECK(!memcmp(img + 32 + 8 * i, img2 + 32 + 8 * i, 7));
    CHECK(xt_scene_apply(img2, len2) == 0);                                 /* a dense image round-trips byte for byte */
    len = xt_scene_encode(img, sizeof(img), 7);
    CHECK(len == len2 && !memcmp(img, img2, len));
    invariants();
    /* the live scene survives every refusal untouched */
    st_take(&a);
    for (i = 0; i < len; i++) {                                              /* truncation, every length */
        CHECK(xt_scene_check(img, i) != 0);
        CHECK(xt_scene_apply(img, i) != 0);
    }
    st_take(&b); CHECK(st_same(&a, &b));
    for (i = 0; i < len; i++)                                                /* every single bit flip */
        for (k = 0; k < 8; k++) {
            memcpy(bad, img, len); bad[i] ^= (unsigned char)(1 << k);
            r = xt_scene_check(bad, len);
            CHECK(r != 0);
            if (i >= 4 && i < 6) CHECK(r == XT_E_NEWER || r == XT_E_VERSION);
            CHECK(xt_scene_apply(bad, len) != 0);
        }
    st_take(&b); CHECK(st_same(&a, &b));
    memcpy(bad, img, len); memset(bad + len, 0, 4);
    CHECK(xt_scene_check(bad, (XTWord)(len + 1)) == XT_E_LENGTH);          /* trailing garbage */
    /* checksum-valid but wrong: each class has its own code */
#define MUT(expr, code) do { memcpy(bad, img, len); expr; reseal(bad, len); CHECK(xt_scene_check(bad, len) == (code)); CHECK(xt_scene_apply(bad, len) == (code)); } while (0)
    MUT(bad[10] = 0, XT_E_ID);
    MUT(bad[10] = 17, XT_E_ID);
    MUT(bad[11] = 0, XT_E_ID);
    MUT(bad[11] = 17, XT_E_ID);
    MUT(bad[12] = 3, XT_E_ID);
    MUT(bad[13] = 0x10, XT_E_ID);
    MUT(bad[13] = 0x0C, XT_E_ID);
    MUT(bad[31] = 1, XT_E_ID);
    MUT(memset(bad + 14, 'x', 16), XT_E_NAME);                              /* no NUL */
    MUT(bad[16] = 7, XT_E_NAME);                                            /* a control character */
    MUT(bad[32] = 99, XT_E_ITEM);                                           /* unknown def */
    MUT(bad[32] = 0, XT_E_ITEM);
    MUT(bad[33] = 200, XT_E_ITEM);                                          /* variant out of range */
    MUT(bad[32 + 6] = (unsigned char)((bad[32 + 6] & 0xF0) | XT_S_WALL), XT_E_ITEM);   /* surface the def cannot use */
    MUT(bad[32 + 6] |= 8, XT_E_ITEM);
    MUT(put16(bad + 32 + 2, 448), XT_E_ITEM);                               /* ornament x beyond the tree */
    MUT(put16(bad + 32 + 4, 272), XT_E_ITEM);
    MUT(bad[32 + 8 * 4 + 6] = (unsigned char)(XT_S_TOPPER | 0x20), XT_E_ITEM);   /* topper index 2 */
    MUT(memcpy(bad + 32 + 8 * 5, bad + 32 + 8 * 4, 8), XT_E_ITEM);          /* two toppers on one anchor */
    MUT(put16(bad + 32 + 8 * 9 + 2, 447 + 1), XT_E_ITEM);                   /* a wall item off the room (record 9: gift/wreath) */
    MUT(bad[30] = 12, XT_E_LENGTH);                                         /* count disagrees with the length */
    memcpy(bad, img, len); bad[30] = 129; reseal(bad, len);
    CHECK(xt_scene_check(bad, len) == XT_E_COUNT);
    /* a count overflow with a consistent length */
    {
        static unsigned char big[34 + 8 * 130];
        memset(big, 0, sizeof(big)); memcpy(big, img, 32);
        put16(big + 6, 34 + 8 * 129); big[30] = 129;
        put16(big + 34 + 8 * 129 - 2, xt_fletcher16(big, 34 + 8 * 129 - 2));
        CHECK(xt_scene_check(big, 34 + 8 * 129) == XT_E_COUNT);
    }
    memcpy(bad, img, len); bad[0] = 'Y'; reseal(bad, len); CHECK(xt_scene_check(bad, len) == XT_E_MAGIC);
    memcpy(bad, img, len); put16(bad + 4, 2); reseal(bad, len);
    CHECK(xt_scene_check(bad, len) == XT_E_NEWER && xt_scene_apply(bad, len) == XT_E_NEWER);
    memcpy(bad, img, len); put16(bad + 4, 0); reseal(bad, len); CHECK(xt_scene_check(bad, len) == XT_E_VERSION);
    memcpy(bad, img, len); put16(bad + 6, (XTWord)(len + 8)); reseal(bad, len); CHECK(xt_scene_check(bad, len) == XT_E_SHORT);
    memcpy(bad, img, len); put16(bad + 6, (XTWord)(len - 8)); reseal(bad, len); CHECK(xt_scene_check(bad, len) == XT_E_LENGTH);
    st_take(&b); CHECK(st_same(&a, &b));
    /* a unique def twice */
    {
        unsigned char two[34 + 8 * 2];
        memset(two, 0, sizeof(two)); memcpy(two, img, 32);
        put16(two + 6, sizeof(two)); two[30] = 2;
        two[32] = 24; two[32 + 6] = XT_S_FLOOR; put16(two + 34, 100); put16(two + 36, 300);
        two[40] = 24; two[40 + 6] = XT_S_FLOOR; put16(two + 42, 200); put16(two + 44, 300);
        put16(two + sizeof(two) - 2, xt_fletcher16(two, sizeof(two) - 2));
        CHECK(xt_scene_check(two, sizeof(two)) == XT_E_ITEM);
        two[40] = 20; put16(two + sizeof(two) - 2, xt_fletcher16(two, sizeof(two) - 2));
        CHECK(xt_scene_check(two, sizeof(two)) == 0);
    }
    /* a file with tied and saturated seq values loads dense, so order commands act */
    {
        unsigned char tie[34 + 8 * 3];
        memset(tie, 0, sizeof(tie)); memcpy(tie, img, 32);
        put16(tie + 6, sizeof(tie)); tie[30] = 3;
        for (i = 0; i < 3; i++) { tie[32 + 8 * i] = 20; tie[32 + 8 * i + 6] = XT_S_FLOOR; put16(tie + 34 + 8 * i, 100 + 40 * i); put16(tie + 36 + 8 * i, 300); tie[32 + 8 * i + 7] = (unsigned char)(i == 2 ? 255 : 7); }
        put16(tie + sizeof(tie) - 2, xt_fletcher16(tie, sizeof(tie) - 2));
        CHECK(xt_scene_apply(tie, sizeof(tie)) == 0);
        CHECK(xt_item[0].seq == 0 && xt_item[1].seq == 1 && xt_item[2].seq == 2);
        CHECK(xt_scene_order(0) == 0 && xt_scene_order(2) == 2);
        CHECK(xt_cmd_order(0, XT_ORD_UP) == 0 && xt_scene_order(0) == 1 && xt_scene_order(1) == 0);
        invariants();
    }
    /* a room that cannot be activated leaves the live scene alone */
    fresh(2, 2, 0);
    CHECK(place(25, 100, 100, 0) == 0);
    st_take(&a);
    h_fail_act = 1; CHECK(xt_scene_apply(img, len) == XT_R_NOMEDIA); h_fail_act = 0;
    st_take(&b); CHECK(st_same(&a, &b));
    /* generation arithmetic modulo 65,536 */
    CHECK(xt_gen_newer(1, 0) && !xt_gen_newer(0, 1) && !xt_gen_newer(5, 5));
    CHECK(xt_gen_newer(0, 65535) && !xt_gen_newer(65535, 0) && xt_gen_newer(100, 65500));
    CHECK(xt_gen_newer(32767, 0) && !xt_gen_newer(32768, 0));
    /* Fletcher-16 reference values */
    CHECK(xt_fletcher16((const XTByte *)"abcde", 5) == 0xC8F0);
    CHECK(xt_fletcher16((const XTByte *)"abcdef", 6) == 0x2057);
    CHECK(xt_fletcher16((const XTByte *)"abcdefgh", 8) == 0x0627);
    CHECK(xt_fletcher16((const XTByte *)"", 0) == 0);
}

static void test_cfg_codec(void)
{
    unsigned char b[XT_CFG_IMG_LEN], c[XT_CFG_IMG_LEN];
    XTWord i, k;
    xt_cfg_defaults();
    CHECK(xt_cfg[XT_CFG_MUSIC] == 1 && xt_cfg[XT_CFG_SLOT] == 255 && xt_cfg[XT_CFG_ROUTE] == 0);
    xt_cfg[XT_CFG_ROUTE] = 3; xt_cfg[XT_CFG_TRACK] = 9; xt_cfg[XT_CFG_QUALITY] = 2; xt_cfg[XT_CFG_SLOT] = 1;
    CHECK(xt_cfg_encode(b, XT_CFG_IMG_LEN - 1, 4) == 0);
    CHECK(xt_cfg_encode(b, sizeof(b), 4) == XT_CFG_IMG_LEN && xt_cfg_check(b, XT_CFG_IMG_LEN) == 0);
    CHECK(xt_img_gen(b) == 4 && b[0] == 'X' && b[2] == 'C');
    xt_cfg_defaults(); xt_cfg_apply(b);
    CHECK(xt_cfg[XT_CFG_ROUTE] == 3 && xt_cfg[XT_CFG_TRACK] == 9 && xt_cfg[XT_CFG_QUALITY] == 2 && xt_cfg[XT_CFG_SLOT] == 1);
    for (i = 0; i < XT_CFG_IMG_LEN; i++) {
        CHECK(xt_cfg_check(b, i) != 0);
        for (k = 0; k < 8; k++) { memcpy(c, b, sizeof(c)); c[i] ^= (unsigned char)(1 << k); CHECK(xt_cfg_check(c, sizeof(c)) != 0); }
    }
    memcpy(c, b, sizeof(c)); c[10 + XT_CFG_QUALITY] = 4; put16(c + 26, xt_fletcher16(c, 26)); CHECK(xt_cfg_check(c, sizeof(c)) == XT_E_ID);
    memcpy(c, b, sizeof(c)); c[10 + XT_CFG_MUSIC] = 2; put16(c + 26, xt_fletcher16(c, 26)); CHECK(xt_cfg_check(c, sizeof(c)) == XT_E_ID);
    memcpy(c, b, sizeof(c)); c[10 + 12] = 1; put16(c + 26, xt_fletcher16(c, 26)); CHECK(xt_cfg_check(c, sizeof(c)) == XT_E_ID);
    memcpy(c, b, sizeof(c)); c[10 + XT_CFG_MIDIMAP] = 1; put16(c + 26, xt_fletcher16(c, 26)); CHECK(xt_cfg_check(c, sizeof(c)) == 0);
    xt_cfg_defaults(); xt_cfg_apply(c); CHECK(xt_cfg[XT_CFG_MIDIMAP] == 1);
    memcpy(c, b, sizeof(c)); c[10 + XT_CFG_MIDIMAP] = 2; put16(c + 26, xt_fletcher16(c, 26)); CHECK(xt_cfg_check(c, sizeof(c)) == XT_E_ID);
    memcpy(c, b, sizeof(c)); c[10 + 9] = 1; put16(c + 26, xt_fletcher16(c, 26)); CHECK(xt_cfg_check(c, sizeof(c)) == XT_E_ID);
    memcpy(c, b, sizeof(c)); put16(c + 4, 2); put16(c + 26, xt_fletcher16(c, 26)); CHECK(xt_cfg_check(c, sizeof(c)) == XT_E_NEWER);
}

int main(void)
{
    test_record_layout();
    test_defs_and_meta();
    test_placement();
    test_hidden();
    test_limit();
    test_commands_and_dirty();
    test_undo_rules();
    test_order();
    test_hit();
    test_set_tree();
    test_set_room();
    test_revision();
    test_codec();
    test_cfg_codec();
    printf("xt_scene_test: %u checks ok\n", checks);
    return 0;
}
