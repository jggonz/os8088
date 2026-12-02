/* xt_cgaswap.c - handing the live scene between the two programs of
 * Christmas Tree Decorator: XMASTREE.O88 (the window) and XMASCGA.O88 (the
 * full-screen colour-CGA one, XMASTREE-SPEC 14.5). SHARED SOURCE: both
 * packages #include this file (and %include xt_cgaswap.inc), never a copy.
 * Colour-CGA lane.
 *
 * The giver writes the live scene, as a save image (10.2) followed by a
 * four-byte trailer {the slot it came from, 1 = unsaved, the tick it was
 * written (word)}, to SYSTEM/APPDATA/XMASSWAP.XMS and starts the other
 * program BY NAME from the launch folder (OSAPI_PKG_START's plain arm,
 * SPEC.md 21.5), then closes without asking to save: the scene goes on in
 * the other program, unsaved state and slot included. Settings are not
 * carried: both programs read and write the same XMASCFGA/B.DAT.
 *
 * NOT the document arm (21.5.3): that one finds the program through the
 * association tables, which hold only packages that DECLARE an extension
 * (54.6) - neither program does - so it answers LD_EBAD. The receiver
 * instead looks for the file at launch and takes it only while it is FRESH
 * (XT_SW_FRESH ticks), so a hand-off left behind by a crash is never
 * mistaken for this launch's; a hand-off taken is deleted.
 *
 * Both calls are UI-task file work with the gfx lock NOT held (an onwake, or
 * the entry proc for xt_swap_arg), as OSAPI_PKG_START requires. Both use
 * xt_scratch; xt_swap_take applies the scene through xt_scene_apply, so the
 * decoration bank must be open and nothing may hold the scratch. */

int xt_pkg_start(const char *name, const void *doc);   /* xt_cgaswap.inc */
#define XT_SW_TRAIL 4
#define XT_SW_MISSING 100              /* xt_swap_give: the program is not there */
#define XT_SW_NOMEM   101              /* ...it is, and does not fit (LD_ENOMEM) */
#define XT_SW_REFUSED 102              /* ...it would not start (a disk error, its own refusal) */

/* the loader's answer (xt_pkg_start) as a hand-off reason */
int xt_sw_why(int ld)
{
    if (!ld) return XT_F_OK;
    if (ld == 2) return XT_SW_MISSING;  /* LD_EBAD */
    if (ld == 5) return XT_SW_NOMEM;    /* LD_ENOMEM */
    return XT_SW_REFUSED;
}
#define XT_SW_FRESH 1092                /* one minute: a floppy load included */
static const char xt_sw_name[] = "XMASSWAP.XMS";
static struct os88_place xt_sw_back;
static int xt_sw_have;                  /* a fresh hand-off is waiting */

/* Give the scene to `pkg` (an 8.3 name in the launch folder `home`). 0 = it
 * started (close now, without asking); else an XT_F_* reason and nothing
 * started: XT_SW_MISSING the program is not in that folder, XT_SW_NOMEM it
 * does not fit (free what you can BEFORE giving: the other program loads into
 * the same memory while you are still open), XT_SW_REFUSED any other refusal. */
int xt_swap_give(const char *pkg, const struct os88_place *home)
{
    unsigned len, t;
    int r;
    if (xt_scr_kind) return XT_F_BUSY;
    if (!xt_room || !xt_tree) return XT_F_BADARG;
    len = xt_scene_encode(xt_scratch, XT_TREEMETA_MAX - XT_SW_TRAIL, 1);
    if (!len) return XT_F_IO;
    t = os88_ticks();
    xt_scratch[len] = xt_cur_slot;
    xt_scratch[len + 1] = (XTByte)(xt_scene_dirty() ? 1 : 0);
    xt_scratch[len + 2] = (XTByte)(t & 0xFF);
    xt_scratch[len + 3] = (XTByte)(t >> 8);
    if (xt_data_enter() != 0) return XT_F_NOFOLDER;
    r = os88_file_write(xt_sw_name, xt_scratch, len + XT_SW_TRAIL) == 0 ? XT_F_OK : XT_F_IO;
    xt_data_back();
    if (r) return r;
    os88_file_here(&xt_sw_back);
    if (os88_file_goto_q_mark(home->clus, home->vol) != 0) return XT_F_NOMEDIA;
    r = xt_sw_why(xt_pkg_start(pkg, 0));
    os88_file_goto_q_mark(xt_sw_back.clus, xt_sw_back.vol);
    return r;
}

/* the hand-off into xt_scratch: its image length, 0 = none or not fresh */
static unsigned xt_sw_read(void)
{
    unsigned got, len, t;
    if (xt_data_enter() != 0) return 0;
    got = os88_file_read(xt_sw_name, xt_scratch, XT_TREEMETA_MAX);
    if (os88_ferr()) got = 0;
    xt_data_back();
    if (got < 10 + XT_SW_TRAIL) return 0;   /* the header; xt_scene_apply checks the rest */
    len = xt_rd16(xt_scratch + 6);
    if (len + XT_SW_TRAIL != got) return 0;
    t = xt_scratch[len + 2] | ((unsigned)xt_scratch[len + 3] << 8);
    if ((unsigned)(os88_ticks() - t) > XT_SW_FRESH) return 0;
    return len;
}

/* At launch: 1 when a fresh hand-off is waiting for this program. Reads the
 * file once to look (xt_scratch is free at launch). */
int xt_swap_arg(void)
{
    xt_sw_have = xt_sw_read() != 0;
    return xt_sw_have;
}

/* Read the hand-off and make it the live scene (room and tree loaded, items
 * validated, history reset): XT_F_OK, or a reason and the scene untouched.
 * Taken, the file is deleted - a second launch never takes it again. */
int xt_swap_take(void)
{
    unsigned len;
    int e;
    if (!xt_sw_have) return XT_F_EMPTY;
    if (xt_scr_kind) return XT_F_BUSY;
    xt_sw_have = 0;
    len = xt_sw_read();
    if (!len) return XT_F_CORRUPT;
    e = xt_scene_apply(xt_scratch, len);
    if (e) return e == XT_R_NOMEDIA || e == XT_R_BADMETA ? XT_F_SCENE : XT_F_CORRUPT;
    xt_cur_slot = xt_scratch[len];
    if (xt_scratch[len + 1]) xt_saved_rev = (XTWord)(xt_rev + 1);   /* still unsaved */
    if (xt_data_enter() == 0) { os88_file_delete(xt_sw_name); xt_data_back(); }
    return XT_F_OK;
}
