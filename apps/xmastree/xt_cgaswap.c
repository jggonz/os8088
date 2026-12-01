/* xt_cgaswap.c - handing the live scene between the two programs of
 * Christmas Tree Decorator: XMASTREE.O88 (the window) and XMASCGA.O88 (the
 * full-screen colour-CGA one, XMASTREE-SPEC 14.5). SHARED SOURCE: both
 * packages #include this file (and %include xt_cgaswap.inc), never a copy.
 * Colour-CGA lane.
 *
 * The giver writes the live scene, as a save image (10.2) followed by two
 * bytes {the slot it came from, 1 = unsaved}, to SYSTEM/APPDATA/XMASSWAP.XMS
 * and starts the other program with that file as its DOCUMENT
 * (OSAPI_PKG_START, SPEC.md 21.5.3) - so the other program cannot tell the
 * hand-off from a double-click, and reads it with os88_arg_file. The giver
 * then closes without asking to save: the scene goes on in the other
 * program, unsaved state and slot included. Settings are not carried: both
 * programs read and write the same XMASCFGA/B.DAT.
 *
 * Both calls are UI-task file work with the gfx lock NOT held (an onwake),
 * as OSAPI_PKG_START requires. xt_swap_take uses xt_scratch and applies the
 * scene through xt_scene_apply, so the decoration bank must be open and
 * nothing may hold the scratch. */

int xt_pkg_start(const char *name, const void *doc);   /* xt_cgaswap.inc */
static char xt_sw_doc[16];              /* 13 name bytes, dw folder, db volume */
static const char xt_sw_name[] = "XMASSWAP.XMS";
static struct os88_place xt_sw_pl, xt_sw_back;
static int xt_sw_have;                  /* launched with the hand-off */

/* Give the scene to `pkg` (an 8.3 name in the launch folder `home`). 0 = it
 * started (close now, without asking); else an XT_F_* reason and nothing
 * started. */
int xt_swap_give(const char *pkg, const struct os88_place *home)
{
    unsigned len;
    int r, i;
    if (xt_scr_kind) return XT_F_BUSY;
    if (!xt_room || !xt_tree) return XT_F_BADARG;
    len = xt_scene_encode(xt_scratch, XT_TREEMETA_MAX - 2, 1);
    if (!len) return XT_F_IO;
    xt_scratch[len] = xt_cur_slot;
    xt_scratch[len + 1] = (XTByte)(xt_scene_dirty() ? 1 : 0);
    if (xt_data_enter() != 0) return XT_F_NOFOLDER;
    os88_file_here(&xt_sw_pl);
    r = os88_file_write(xt_sw_name, xt_scratch, len + 2) == 0 ? XT_F_OK : XT_F_IO;
    xt_data_back();
    if (r) return r;
    for (i = 0; i < 13; i++) xt_sw_doc[i] = xt_sw_name[i];
    xt_sw_doc[13] = (char)(xt_sw_pl.clus & 0xFF);
    xt_sw_doc[14] = (char)(xt_sw_pl.clus >> 8);
    xt_sw_doc[15] = (char)xt_sw_pl.vol;
    os88_file_here(&xt_sw_back);
    if (os88_file_goto_q_mark(home->clus, home->vol) != 0) return XT_F_NOMEDIA;
    r = xt_pkg_start(pkg, xt_sw_doc) == 0 ? XT_F_OK : XT_F_NOMEDIA;
    os88_file_goto_q_mark(xt_sw_back.clus, xt_sw_back.vol);
    return r;
}

/* At launch, before anything else asks os88_arg_file (it is read-and-clear):
 * 1 when this instance was started with the hand-off file. */
int xt_swap_arg(void)
{
    static char nm[13];
    int i;
    xt_sw_have = 0;
    if (os88_arg_file(nm, &xt_sw_pl) != 0) return 0;
    for (i = 0; i < 13; i++) {
        if (nm[i] != xt_sw_name[i]) return 0;
        if (!nm[i]) break;
    }
    xt_sw_have = 1;
    return 1;
}

/* Read the hand-off and make it the live scene (room and tree loaded, items
 * validated, history reset): XT_F_OK, or a reason and the scene untouched. */
int xt_swap_take(void)
{
    unsigned got, len;
    int e;
    if (!xt_sw_have) return XT_F_EMPTY;
    if (xt_scr_kind) return XT_F_BUSY;
    xt_sw_have = 0;
    os88_file_here(&xt_sw_back);
    if (os88_file_goto_q_mark(xt_sw_pl.clus, xt_sw_pl.vol) != 0) return XT_F_NOMEDIA;
    got = os88_file_read(xt_sw_name, xt_scratch, XT_TREEMETA_MAX);
    e = os88_ferr();
    os88_file_goto_q_mark(xt_sw_back.clus, xt_sw_back.vol);
    if (e || got < 36) return XT_F_CORRUPT;
    len = xt_rd16(xt_scratch + 6);
    if (len + 2 != got) return XT_F_CORRUPT;
    e = xt_scene_apply(xt_scratch, len);
    if (e) return e == XT_R_NOMEDIA || e == XT_R_BADMETA ? XT_F_SCENE : XT_F_CORRUPT;
    xt_cur_slot = xt_scratch[len];
    if (xt_scratch[len + 1]) xt_saved_rev = (XTWord)(xt_rev + 1);   /* still unsaved */
    return XT_F_OK;
}
