/* Christmas Tree Decorator: scene model, history, codec and transport.
 * XMASTREE-SPEC sections 2, 4.5, 4.6, 5.3, 6, 10 and 13.
 *
 * OS-free except xt_files.c (os88_file_*, os88_fs_op, xt_data_enter/back).
 * Every module is plain C for SmallerC: addressable objects are globals or
 * function statics, no struct assignment, no long, no recursion, no taking
 * the address of an overlay function. Under XT_HOST the word types are the
 * 16-bit ones and os88_mem* map to libc, so the host harness compiles the
 * PRODUCTION .c files. */
#ifndef XT_SCENE_H
#define XT_SCENE_H
#ifdef XT_SCENE_OVL
#include "xt_scene_ovl.h"
#endif

#ifdef XT_HOST
#include <stdint.h>
#include <string.h>
#ifndef XT_TYPES
#define XT_TYPES
typedef uint16_t XTWord;
typedef int16_t XTInt;
#endif
#define os88_memset(d, v, n) memset((d), (v), (n))
#define os88_memcpy(d, s, n) memcpy((d), (s), (n))
#else
#ifndef XT_TYPES
#define XT_TYPES
typedef unsigned XTWord;
typedef int XTInt;
#endif
#endif
#ifndef XT_BYTE_DEFINED
#define XT_BYTE_DEFINED
typedef unsigned char XTByte;
#endif

/* ---- limits (XMASTREE-SPEC 2, 3.2) --------------------------------------- */
#ifndef XT_ROOM_W
#define XT_ROOM_W 448
#endif
#ifndef XT_ROOM_H
#define XT_ROOM_H 336
#endif
#ifndef XT_ITEMS_MAX
#define XT_ITEMS_MAX 128
#endif
#ifndef XT_UNDO_MAX
#define XT_UNDO_MAX 24
#endif
#define XT_NAME_LEN 16          /* 15 characters + NUL */
/* The room meta layout is fixed (4.5): 68 + 588 = 656 bytes exactly. The
 * tree meta layout bounds at 26 + 510 + 9 paths x 81 = 1,265 bytes. Both are
 * under the spec's 1,024 / 1,536 ceilings and sized to what the layout can
 * actually hold. */
#ifndef XT_ROOMMETA_MAX
#define XT_ROOMMETA_MAX 656
#endif
#ifndef XT_TREEMETA_MAX
#define XT_TREEMETA_MAX 1280
#endif
#define XT_SNAP_RANGE 12        /* shelf snap, pixels (6.5) */
/* toppers and paths snap from anywhere over the tree's bounding box; outside it XT_R_FAR */
#define XT_REMAP_RANGE 4        /* remap snap reach, in 4-px canopy cells = 16 px */

/* ---- surfaces (5.3), layers (6.2) ---------------------------------------- */
#define XT_S_WALL 0
#define XT_S_SHELF 1
#define XT_S_FLOOR 2
#define XT_S_FLOORBACK 3
#define XT_S_TREE 4
#define XT_S_TOPPER 5
#define XT_S_DRAPE 6
#define XT_S_STRING 7
#define XT_SM(b) (1 << (b))
#define XT_L_WALL 0
#define XT_L_SHELF 1
#define XT_L_FLOORBACK 2
#define XT_L_TREE 3             /* the tree itself: never an item */
#define XT_L_ATTACH 4           /* drape, string, ornaments, topper, in that order */
#define XT_L_FLOOR 5

/* ---- definition flags (5.3) ---------------------------------------------- */
#define XT_DF_UNIQUE 1
#define XT_DF_HANG 2
#define XT_DF_SNAPBASE 4
#define XT_DF_PATH 8

/* ---- effects byte (10.2) -------------------------------------------------- */
#define XT_FX_FIRE 1
#define XT_FX_SNOW 2
#define XT_FX_LIGHTS_SHIFT 2
#define XT_FX_LIGHTS_MASK 12
#define XT_LIGHTS_OFF 0
#define XT_LIGHTS_STEADY 1
#define XT_LIGHTS_TWINKLE 2
#define XT_FX_LIGHTS(fx) (((fx) >> XT_FX_LIGHTS_SHIFT) & 3)

/* ---- reason codes: every command and test answers one of these ----------- *
 * 0 = done, 1 = nothing to do (not an error, nothing recorded); the rest are
 * refusals the UI turns into a plain-words message.                          */
#define XT_R_OK 0
#define XT_R_NOOP 1
#define XT_R_FULL 2             /* 128 items placed */
#define XT_R_UNIQUE 3           /* a second cat */
#define XT_R_NODEF 4            /* unknown decoration id */
#define XT_R_NOWALL 5           /* needs a wall */
#define XT_R_NOSHELF 6          /* needs a mantel or sill */
#define XT_R_NOFLOOR 7          /* needs the floor */
#define XT_R_NOTREE 8           /* not on the branches */
#define XT_R_STAND 9            /* on the stand or pot */
#define XT_R_NOANCHOR 10        /* no free topper anchor */
#define XT_R_NOPATH 11          /* no free garland / light path */
#define XT_R_FAR 12             /* a free anchor or path exists but not near */
#define XT_R_SURFACE 13         /* several surfaces offered, none fits here */
#define XT_R_EDGE 14            /* outside the room */
#define XT_R_NOVARIANT 15       /* no such colour / style */
#define XT_R_BADIDX 16          /* no such placed item */
#define XT_R_NOMEDIA 17         /* the room or tree could not be loaded */
#define XT_R_BADMETA 18         /* its metadata failed validation */
#define XT_R_NOHEAT 19          /* no fire in this room */
#define XT_R_NOTHING 20         /* nothing to undo / redo */
#define XT_R_BUSY 21            /* staging area in use */
#define XT_R_NOSTAGE 22         /* commit without a matching stage */
#define XT_R_NOSCENE 23         /* no room/tree loaded yet */
#define XT_R_BADFX 24           /* impossible effects byte */
#define XT_R_BADARG 25
#define XT_R_HIDDEN 26          /* a wall / floor-back item wholly behind the tree (qa2-14): "The tree would hide that." */
#define XT_R_LAST 26            /* the highest XT_R_* code: keep it in step when one is added (the UI's message table ends here) */

/* ---- the placed item (6.1) and the definition (5.3) ---------------------- */
typedef struct {
    XTByte def, var;            /* def 0 = free slot */
    XTWord x, y;                /* pivot; tree-local for TREE/TOPPER/DRAPE/STRING */
    XTByte attach;              /* low nibble surface bit, high nibble index */
    XTByte seq;                 /* order within its layer, higher is nearer */
} XTItem;
typedef char xt_item_size_check[(sizeof(XTItem) == 8) ? 1 : -1];

typedef struct {
    XTByte id, cat, surf, flags, nvar, nframes;
    XTWord spr0;
    XTByte w, h, px, py, tab, slot;
    XTWord name;
} XTDef;

/* ---- meta layouts, byte offsets (4.5, 4.6) -------------------------------- */
#define XT_RM_ID 0
#define XT_RM_FLAGS 1           /* bit0 heat source, bit1 it is a stove */
#define XT_RM_NANCHOR 2
#define XT_RM_NSHELF 3
#define XT_RM_ANCHOR 4          /* 3 x {dw x, dw y} */
#define XT_RM_HEAT 16           /* {dw x, dw y, dw w, dw h} */
#define XT_RM_GLASS 24          /* {dw x, dw y, db wb, db 0, dw h} */
#define XT_RM_SHELF 32          /* 6 x {dw x1, dw x2, dw y} */
#define XT_RM_GRID 68           /* 56 x 42 cells, 2 bits each */
#define XT_RM_LEN 656
#define XT_RF_HEAT 1
#define XT_RF_STOVE 2
#define XT_TM_ID 0
#define XT_TM_FLAGS 1           /* bit0 small toppers */
#define XT_TM_W 2
#define XT_TM_H 4
#define XT_TM_PIVX 6
#define XT_TM_PIVY 8
#define XT_TM_STANDY 10
#define XT_TM_NTOP 12
#define XT_TM_NDRAPE 13
#define XT_TM_NSTRING 14
#define XT_TM_TOPPER 16         /* 2 x {dw x, dw y} */
#define XT_TM_GW 24
#define XT_TM_GH 25
#define XT_TM_GRID 26           /* (gw*gh+7)/8 bytes, then the paths */

/* ============================ hooks (other lanes) =========================== *
 * The harness stubs these; on the target the lead binds them.               */
/* Fill dst with the 16-byte record of decoration `id`; 1 when known, else 0. */
extern int xt_defrec(XTWord id, XTByte *dst);
/* Read the RAW META of room (kind 1) or tree (kind 2) `id` into dst (cap
 * bytes) WITHOUT touching any art; its length, or 0 when it cannot be read.
 * A cheap read: used to stage a prompt's counts. */
extern XTWord xt_hook_meta(XTWord kind, XTWord id, XTByte *dst, XTWord cap);
/* Make `room` and `tree` the current art (0 = keep the current one). Each
 * is its own atomic load (DECISIONS qa2-08): on success the hook has called
 * xt_room_meta_set() / xt_tree_meta_set() with the new meta; on failure it
 * returns nonzero, and a part that DID load stays loaded (xt_art_have says
 * which), so a second call reads only what is still missing. It calls
 * xt_room_meta_check()/xt_tree_meta_check() before it swaps art. */
extern int xt_hook_activate(XTWord room, XTWord tree);
/* 1 when room (kind 1) or tree (kind 2) `id` is the loaded, current art. */
extern int xt_art_have(XTWord kind, XTWord id);
/* An abandoned two-load change: the art goes back to what the scene names
 * (freed now, re-read by the next wake). */
extern void xt_art_sync(void);
/* A logical rectangle (inclusive) that must be recomposed. */
extern void xt_dirty(XTInt x1, XTInt y1, XTInt x2, XTInt y2);
/* 1 when slot `slot` draws an opaque pixel at room point (x,y). */
extern int xt_px_opaque(XTWord slot, XTInt x, XTInt y);
/* The data folder (SYSTEM/APPDATA): 0 ok, -1 not there. Always paired. */
extern int xt_data_enter(void);
extern void xt_data_back(void);
/* Stand in the LAUNCH folder (re-mounting its volume) and confirm the package's own
 * file is there: 0 ok, else XT_F_NEEDPROG with nothing moved. xt_prog_back() returns
 * to where the instance stood. xt_files.c defines them on the target; the harness stubs them. */
extern int xt_prog_enter(void);
extern void xt_prog_back(void);

/* ================================ scene state ============================== */
extern XTItem xt_item[XT_ITEMS_MAX];
extern XTByte xt_room, xt_tree, xt_anchor, xt_fx;   /* ids 0 = none */
extern XTByte xt_nitems;
extern char xt_name[XT_NAME_LEN];
extern XTWord xt_rev, xt_saved_rev;
extern XTByte xt_readonly;      /* set by the platform for a second instance */

int xt_scene_dirty(void);                       /* rev != saved_rev */
void xt_scene_mark_saved(void);
void xt_name_set(const char *s);                /* printable ASCII, 15 chars */
/* Start a bare scene in (room, tree, anchor): activates both, clears items,
 * effects, name and history. XT_R_NOMEDIA/BADMETA with neither part loaded
 * leave the scene untouched; with ONE part loaded (a room and a tree on two
 * disks, DECISIONS qa2-08) the new scene has started with that part and the
 * other one current before, xt_start_part says which (1 room, 2 tree), and
 * a second call loads only the other. */
int xt_scene_start(XTWord room, XTWord tree, XTWord anchor);
extern int xt_start_part;

/* ---- definitions --------------------------------------------------------- */
XTDef *xt_def(XTWord id);       /* 0 when unknown; valid until the next call */
void xt_def_flush(void);        /* drop the one-entry cache (bank reloaded) */

/* ---- meta (live buffers) ---------------------------------------------------- */
int xt_room_meta_check(const XTByte *m, XTWord len);   /* 0 ok, else XT_R_BADMETA */
int xt_tree_meta_check(const XTByte *m, XTWord len);
void xt_room_meta_set(const XTByte *m, XTWord len);    /* after a passing check */
void xt_tree_meta_set(const XTByte *m, XTWord len);
XTWord xt_rm_w(XTWord off);     /* live room meta, little-endian word at off */
XTByte xt_rm_b(XTWord off);
XTWord xt_tm_w(XTWord off);
XTByte xt_tm_b(XTWord off);
XTByte xt_room_cell(XTInt cx, XTInt cy);        /* surface grid: 0 none 1 wall 2 floor */
XTInt xt_anchor_x(XTWord n);    /* room anchor n, room logical */
XTInt xt_anchor_y(XTWord n);
int xt_tree_canopy(XTInt lx, XTInt ly);         /* tree-local pixel in foliage */
XTInt xt_tree_x(void);          /* room x of the tree sprite's left edge (multiple of 8) */
XTInt xt_tree_y(void);          /* room y of its top edge */
XTInt xt_tree_base_x(void);     /* room point under the trunk: the skirt snaps here */
XTInt xt_tree_base_y(void);
/* tree path n (drapes first, then strings): offset of its point list in the
 * tree meta (db npts, then npts x {db x, db y/2}); 0 when there is none. */
XTWord xt_tree_path(XTWord n);

/* ---- draw order ------------------------------------------------------------- */
XTWord xt_scene_order(XTWord pos);      /* slot index at draw position pos (0 = back) */
XTWord xt_scene_nbelow(void);           /* positions [0,n) draw before the tree (layers 0..2) */
XTWord xt_item_layer(XTWord slot);      /* XT_L_WALL..XT_L_FLOOR (never XT_L_TREE) */
void xt_order_rebuild(void);            /* after a bulk change */

/* ---- geometry ----------------------------------------------------------------- */
extern XTInt xt_bx1, xt_by1, xt_bx2, xt_by2;   /* result of xt_bounds_*, inclusive,
                                                   clipped to the room; empty = x2 < x1 */
int xt_item_hidden(void);                        /* xt_bx1..by2 lies wholly in the tree's foliage (qa2-14) */
void xt_bounds_rec(const XTByte *rec8);         /* bounds of a packed record */
/* qa1-12 (runtime lane, xt_pack.c): an item's sprite, top left and size on
 * THIS tree - a topper on a small-topper tree (XT_TM_FLAGS bit0) is its
 * _SMALL form. (x, y) is its room-logical pivot; surf -1: a preview's. Out: xt_look_spr, xt_look_x,
 * xt_look_y, xt_look_w, xt_look_h; returns 1 for the small form. Resident in
 * XMASTREE (every item drawn asks); overlay in XMASCGA (its resident is
 * full: apps/xmascga/xmascga.c defines xt_look as ovl_xt_look). */
int xt_look(XTDef *d, int var, int surf, int x, int y);
extern unsigned xt_look_spr;
extern int xt_look_x, xt_look_y, xt_look_w, xt_look_h;
void xt_bounds_item(XTWord slot);
/* placement test (6.5): the cursor position in room logical coordinates; the
 * result lands in the xt_pt_* globals. Returns 1 when the placement is valid. */
extern XTInt xt_pt_x, xt_pt_y;          /* the coordinates to store (tree-local for tree surfaces) */
extern XTInt xt_pt_rx, xt_pt_ry;        /* the same pivot in room coordinates (for the preview) */
extern XTByte xt_pt_attach;
extern XTByte xt_pt_reason;             /* XT_R_* */
extern XTByte xt_pt_rec[8];             /* the candidate as a packed record (var 0) */
extern XTInt xt_pt_bx1, xt_pt_by1, xt_pt_bx2, xt_pt_by2;   /* its bounds */
int xt_place_test(XTWord def, XTInt x, XTInt y);
int xt_place_test_ex(XTWord def, XTInt x, XTInt y, XTInt ignore_slot);
/* topmost placed item whose bounds hold (x,y) and whose pixel is opaque; -1 */
int xt_hit(XTInt x, XTInt y);

/* ---- record packing (explicit little-endian byte offsets, 6.1) ------------- */
XTWord xt_rd16(const XTByte *p);
void xt_wr16(XTByte *p, XTWord v);
void xt_item_pack(XTByte *dst8, XTWord slot);
void xt_item_unpack(XTWord slot, const XTByte *src8);

/* ---- low-level slot write: keeps the draw order and counts right ---------- */
void xt_slot_set(XTWord slot, const XTByte *rec8);     /* rec8 == 0 frees the slot */
int xt_slot_free(void);                                 /* lowest free slot or -1 */
XTByte xt_rank(XTByte attach);                          /* sort rank of an attach byte */
int xt_seq_extreme(XTByte rank, XTInt ignore, int want_max);   /* -1 when the rank is empty */
void xt_renumber(XTByte rank, XTByte base);
int xt_activate(XTWord room, XTWord tree);              /* via xt_hook_activate; 0 keeps */
int xt_try_surface(XTWord def, XTByte surf, XTInt x, XTInt y);  /* one surface, 0 = fits */
void xt_dirty_cur(void);        /* xt_dirty() of the current xt_b* bounds */
void xt_dirty_all(void);
void xt_dirty_tree(void);       /* tree sprite plus everything bound to it */

/* staging area shared by the prompts and the file transport (1,280 bytes) */
extern XTByte xt_scratch[XT_TREEMETA_MAX];
extern XTByte xt_scr_kind;      /* 0 free, 1 room meta staged, 2 tree meta staged */
extern XTWord xt_scr_id;

/* meta views: the placement code reads through these so a prompt can count
 * against a STAGED room or tree. Never leave them pointing away. */
extern const XTByte *xt_vrm;
extern const XTByte *xt_vtm;
void xt_view_live(void);

/* ================================ undo.c ================================== */
#define XT_ORD_FRONT 0
#define XT_ORD_BACK 1
#define XT_ORD_UP 2
#define XT_ORD_DOWN 3
#define XT_ROOM_KEEP 0          /* keep what fits */
#define XT_ROOM_BARE 1          /* start bare */
#define XT_TREE_REMAP 0
#define XT_TREE_RESET 1         /* remove tree decorations */

void xt_hist_reset(void);
XTWord xt_undo_count(void);
XTWord xt_redo_count(void);
int xt_cmd_place(XTWord def, XTInt x, XTInt y, XTByte var);   /* the new slot is xt_last_slot */
int xt_cmd_move(XTWord slot, XTInt x, XTInt y);
int xt_cmd_remove(XTWord slot);
int xt_cmd_recolour(XTWord slot, XTByte var);
int xt_cmd_cycle(XTWord slot);                                /* next variant, wrapping */
int xt_cmd_order(XTWord slot, XTWord op);
int xt_cmd_effects(XTByte fx);
int xt_cmd_anchor(XTWord n);
int xt_cmd_clear(void);
int xt_undo(void);
int xt_redo(void);
extern XTInt xt_last_slot;      /* slot touched by the last place / move */

/* prompts: stage, read the counts, then commit or cancel. A stage replaces
 * any earlier one and holds the shared scratch until committed or cancelled. */
int xt_stage_tree(XTWord id);
int xt_stage_room(XTWord id);
XTWord xt_stage_total(void);    /* items the change touches (tree: tree-attached; room: room items) */
XTWord xt_stage_removed(void);  /* of them, how many the REMAP / KEEP choice would remove */
void xt_stage_cancel(void);
int xt_cmd_set_tree(XTByte mode);       /* commits the staged tree */
int xt_cmd_set_room(XTByte mode, XTWord anchor);  /* commits the staged room */

/* ================================ codec.c ================================== */
#define XT_E_OK 0
#define XT_E_SHORT 32           /* truncated */
#define XT_E_MAGIC 33
#define XT_E_NEWER 34           /* a version this build does not know */
#define XT_E_VERSION 35         /* version 0 or otherwise unknown and older */
#define XT_E_LENGTH 36
#define XT_E_SUM 37
#define XT_E_ID 38              /* room, tree, anchor, effects or a settings field out of range */
#define XT_E_COUNT 39
#define XT_E_ITEM 40            /* unknown def, bad variant/surface/coordinates, duplicate */
#define XT_E_NAME 41
#define XT_SCENE_MAX (32 + 8 * XT_ITEMS_MAX + 2)
#define XT_CFG_LEN 16
#define XT_CFG_IMG_LEN 28
#define XT_CFG_ROUTE 0          /* 0 auto 1 off 2 speaker 3 fm 4 midi */
#define XT_CFG_MUSIC 1
#define XT_CFG_EFFECTS 2
#define XT_CFG_REPEAT 3
#define XT_CFG_SHUFFLE 4
#define XT_CFG_TRACK 5
#define XT_CFG_QUALITY 6        /* 0 auto 1 low 2 normal 3 high */
#define XT_CFG_SLOT 7           /* last slot 0..3, 255 none */
#define XT_CFG_MIDIMAP 8        /* MIDI program map: 0 General MIDI, 1 MT-32; bytes 9-15 stay zero */
extern XTByte xt_cfg[XT_CFG_LEN];

XTWord xt_fletcher16(const XTByte *p, XTWord n);
XTWord xt_img_gen(const XTByte *buf);                  /* generation field (offset 8) */
int xt_gen_newer(XTWord a, XTWord b);                  /* a is newer than b, mod 65,536 */
XTWord xt_scene_encode(XTByte *buf, XTWord cap, XTWord gen);   /* length, 0 if cap too small */
int xt_scene_check(const XTByte *buf, XTWord len);     /* full validation, changes nothing */
int xt_scene_apply(const XTByte *buf, XTWord len);     /* check + activate + replace; resets history */
XTWord xt_cfg_encode(XTByte *buf, XTWord cap, XTWord gen);
int xt_cfg_check(const XTByte *buf, XTWord len);
void xt_cfg_apply(const XTByte *buf);                  /* after a passing check */
void xt_cfg_defaults(void);

/* ================================ files.c ================================== */
#define XT_F_OK 0
#define XT_F_EMPTY 1            /* nothing saved there (not an error) */
#define XT_F_NOMEDIA 2          /* no disk / disk gone: insert the disk */
#define XT_F_NOFOLDER 3         /* SYSTEM/APPDATA missing */
#define XT_F_READONLY 4         /* second instance */
#define XT_F_PROTECT 5          /* write-protected disk */
#define XT_F_FULL 6             /* disk or directory full */
#define XT_F_IO 7               /* read or write error */
#define XT_F_VERIFY 8           /* written but did not read back right */
#define XT_F_CORRUPT 9          /* damaged: nothing usable */
#define XT_F_NEWER 10           /* saved by a newer version */
#define XT_F_BUSY 11            /* the scratch is held by a prompt */
#define XT_F_BADARG 12
#define XT_F_SCENE 13           /* it read fine but the room/tree could not be loaded */
#define XT_F_NEEDPROG 14        /* the program disk is not in: nothing was read or written (qa2-01) */
#define XT_SLOTS 4
#define XT_SLOT_EMPTY 0
#define XT_SLOT_USED 1
#define XT_SLOT_BAD 2
#define XT_SLOT_NEWER 3

extern XTByte xt_dir_st[XT_SLOTS];
extern char xt_dir_name[XT_SLOTS][XT_NAME_LEN];
extern XTByte xt_dir_room[XT_SLOTS], xt_dir_tree[XT_SLOTS], xt_dir_items[XT_SLOTS];
extern XTByte xt_dir_err;       /* why the last directory query could not look (XT_F_*) */
extern XTByte xt_cur_slot;      /* the slot the live scene came from / went to, 255 none */
int xt_files_dir(void);                         /* fills xt_dir_*; XT_F_OK or why not */
int xt_files_load_slot(XTWord slot);
int xt_files_save_slot(XTWord slot);            /* saves the live scene + name */
int xt_files_cfg_load(void);                    /* defaults when empty: XT_F_EMPTY */
int xt_files_cfg_save(void);

#endif
