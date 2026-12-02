/* The cold half of the scene lane, as ovl_* renames (XMASTREE-SPEC 1.1, SPEC.md
 * 73.14). xt_scene.h includes this when the package defines XT_SCENE_OVL
 * BEFORE including it; the C names stay xt_* everywhere else. Split by
 * FREQUENCY: everything below runs on a discrete user action (a menu command,
 * a dialog, undo, a save) - never per mouse move, per frame or per repaint
 * strip. The resident half is the placement test, bounds, draw order, hit
 * test and the place / move / remove commands. No function here has its
 * address taken (the gate refuses that). Sizes: see the lane report. */
#ifndef XT_SCENE_OVL_H
#define XT_SCENE_OVL_H
/* xt_scene.c: meta validation, start, activation, bulk helpers */
#define xt_room_meta_check ovl_xt_room_meta_check
#define xt_tree_meta_check ovl_xt_tree_meta_check
#define xt_name_set ovl_xt_name_set
#define xt_activate ovl_xt_activate
#define xt_scene_start ovl_xt_scene_start
#define xt_try_surface ovl_xt_try_surface
#define xt_dirty_tree ovl_xt_dirty_tree
#define xt_renumber ovl_xt_renumber
#define xt_order_rebuild ovl_xt_order_rebuild
/* xt_undo.c: order, effects, anchor, clear, undo/redo, tree and room prompts, remap */
#define xt_cmd_order ovl_xt_cmd_order
#define xt_cmd_effects ovl_xt_cmd_effects
#define xt_apply_fx ovl_xt_apply_fx
#define xt_cmd_anchor ovl_xt_cmd_anchor
#define xt_cmd_clear ovl_xt_cmd_clear
#define xt_snap_begin ovl_xt_snap_begin
#define xt_snap_swap ovl_xt_snap_swap
#define xt_stage_tree ovl_xt_stage_tree
#define xt_stage_room ovl_xt_stage_room
#define xt_cmd_set_tree ovl_xt_cmd_set_tree
#define xt_cmd_set_room ovl_xt_cmd_set_room
#define xt_canopy_box ovl_xt_canopy_box
#define xt_snap_canopy ovl_xt_snap_canopy
#define xt_remap_rec ovl_xt_remap_rec
#define xt_count_tree ovl_xt_count_tree
#define xt_count_room ovl_xt_count_room
#define xt_room_item ovl_xt_room_item
#define xt_cmd_recolour ovl_xt_cmd_recolour
#define xt_cmd_cycle ovl_xt_cmd_cycle
#define xt_set_seq ovl_xt_set_seq
#define xt_hist_apply ovl_xt_hist_apply
#define xt_undo ovl_xt_undo
#define xt_redo ovl_xt_redo
/* xt_codec.c: the whole codec */
#define xt_fletcher16 ovl_xt_fletcher16
#define xt_img_gen ovl_xt_img_gen
#define xt_gen_newer ovl_xt_gen_newer
#define xt_item_unpack ovl_xt_item_unpack
#define xt_scene_encode ovl_xt_scene_encode
#define xt_scene_check ovl_xt_scene_check
#define xt_scene_apply ovl_xt_scene_apply
#define xt_cfg_defaults ovl_xt_cfg_defaults
#define xt_cfg_encode ovl_xt_cfg_encode
#define xt_cfg_check ovl_xt_cfg_check
#define xt_cfg_apply ovl_xt_cfg_apply
/* xt_files.c: the whole transport */
#define xt_prog_enter ovl_xt_prog_enter
#define xt_prog_back ovl_xt_prog_back
#define xt_fenter ovl_xt_fenter
#define xt_fleave ovl_xt_fleave
#define xt_files_dir ovl_xt_files_dir
#define xt_files_load_slot ovl_xt_files_load_slot
#define xt_files_save_slot ovl_xt_files_save_slot
#define xt_files_cfg_load ovl_xt_files_cfg_load
#define xt_files_cfg_save ovl_xt_files_cfg_save
#define xt_setname ovl_xt_setname
#define xt_fmap ovl_xt_fmap
#define xt_opbegin ovl_xt_opbegin
#define xt_rdfile ovl_xt_rdfile
#define xt_scan ovl_xt_scan
#define xt_newest ovl_xt_newest
#define xt_why_none ovl_xt_why_none
#define xt_load_image ovl_xt_load_image
#define xt_save ovl_xt_save
#endif
