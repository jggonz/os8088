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
static XTByte xt_sw_probe[2];

/* Is `pkg` in the launch folder `home`? XT_F_OK; XT_F_NEEDPROG when THIS
 * program's own file is not there either - on a floppy that is the program
 * disk being out (a content disk in its place, qa2-22), so the caller asks
 * for it with its existing prompt; XT_SW_MISSING only when our own file is
 * there and the other is not (always the case on a fixed disk); XT_F_NOMEDIA
 * when the folder cannot be reached at all.
 * CALL IT BEFORE RELEASING ANYTHING for the hand-off (qa2-11): a giver that
 * frees its art and then finds no program has a window to rebuild. Stands
 * in the folder for a one-byte read - "too big" is the file being there
 * (xt_files.c's xt_prog_enter pattern) - and comes back. In the overlay of
 * both programs: a menu command's path, not a keystroke's. */
int ovl_xt_swap_ready(const char *pkg, const struct os88_place *home)
{
    int r;
    os88_file_here(&xt_sw_back);
    if (os88_file_goto_q_mark(home->clus, home->vol) != 0) return XT_F_NOMEDIA;
    (void)os88_file_read(pkg, xt_sw_probe, 1);
    r = XT_F_OK;
    if (os88_ferr() != OS88_FERR_BIG) {
        (void)os88_file_read(XT_PROG_NAME, xt_sw_probe, 1);
        r = os88_ferr() == OS88_FERR_BIG ? XT_SW_MISSING : XT_F_NEEDPROG;
    }
    os88_file_goto_q_mark(xt_sw_back.clus, xt_sw_back.vol);
    return r;
}

#ifndef XT_CGA4
int xt_swap_give(const char *pkg, const struct os88_place *home);
/* The window's whole way out (qa2-11): is the program there, then let the
 * art go (it loads into that memory), then give. Refused after the release,
 * the art is read back NOW, under this wake - so the caller's own status
 * line, set after we return, is the last word and no "Loading..." outlives
 * it - and the kicked wake repaints. Refused before it, nothing was let go.
 * XT_F_OK = it started: close. Else the reason, as xt_swap_give's. */
int ovl_xt_swap_out(const char *pkg, const struct os88_place *home)
{
    int r;
    r = ovl_xt_swap_ready(pkg, home);
    if (r) return r;
    xt_pf_release();
    r = xt_swap_give(pkg, home);
    if (r == XT_F_OK) return r;
    if (xt_bank_open() == 0 && xp_stale()) (void)xp_reload();
    xt_pf_reacquire();
    return r;
}
#endif

/* Give the scene to `pkg` (an 8.3 name in the launch folder `home`). 0 = it
 * started (close now, without asking); else an XT_F_* reason and nothing
 * started: XT_SW_MISSING the program is not in that folder (asked first,
 * before the hand-off file is written - but ask ovl_xt_swap_ready yourself
 * before freeing anything), XT_SW_NOMEM it
 * does not fit (free what you can BEFORE giving: the other program loads into
 * the same memory while you are still open), XT_SW_REFUSED any other refusal. */
int xt_swap_give(const char *pkg, const struct os88_place *home)
{
    unsigned len, t;
    int r;
    if (xt_scr_kind) return XT_F_BUSY;
    if (!xt_room || !xt_tree) return XT_F_BADARG;
    r = ovl_xt_swap_ready(pkg, home);   /* no hand-off file for a program that is not there */
    if (r) return r;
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
    if (r == XT_SW_MISSING) r = XT_SW_REFUSED;  /* it is there (probed): LD_EBAD is a refusal (qa2-21) */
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

/* STEP 1 OF TWO (qa2-17): the hand-off is read ONCE, at launch, while the
 * program disk is in, into a claim of its own (xt_scratch is the slot
 * reads' and the selectors' meanwhile), and the file is DELETED - so no art
 * prompt, Retry or Cancel ever needs the file or its disk again. 1 while a
 * hand-off is held (every later call answers from memory); 0 none. With no
 * memory for the claim it falls back to the file, kept until it is taken. */
unsigned xt_sw_seg, xt_sw_len;          /* the held image + trailer; 0 none */
int xt_swap_arg(void)
{
    unsigned len;
    if (xt_sw_seg || xt_sw_have) return 1;
    len = xt_sw_read();
    if (!len) return 0;
    xt_sw_seg = os88_mem_claim_p((len + XT_SW_TRAIL + 15) >> 4);
    if (!xt_sw_seg) { xt_sw_have = 1; return 1; }
    os88_seg_put(xt_sw_seg, 0, xt_scratch, len + XT_SW_TRAIL);
    xt_sw_len = len;
    if (xt_data_enter() == 0) { os88_file_delete(xt_sw_name); xt_data_back(); }
    return 1;
}

/* the held hand-off back into xt_scratch: its image length, 0 none */
static unsigned ovl_xt_sw_get(void)
{
    if (xt_sw_seg) { os88_seg_get(xt_scratch, xt_sw_seg, 0, xt_sw_len + XT_SW_TRAIL); return xt_sw_len; }
    if (xt_sw_have) return xt_sw_read();
    return 0;
}

/* the hand-off is the live scene now: let the held copy and the file go */
static void ovl_xt_sw_done(void)
{
    if (xt_sw_seg) { os88_mem_free(xt_sw_seg); xt_sw_seg = 0; }
    else if (xt_sw_have && xt_data_enter() == 0) { os88_file_delete(xt_sw_name); xt_data_back(); }
    xt_sw_have = 0;
}

#ifdef XT_CGA4
/* XMASCGA's step 1 of two (qa2-17): the hand-off read AND DELETED before any
 * art is asked for - so an insert-disk prompt for the art never needs this
 * file, or the disk it is on, again. Its image length in xt_scratch (0 =
 * none or not fresh); the trailer's slot and unsaved flag kept here. Step 2
 * is the caller's xt_scene_apply, repeatable on its own. */
XTByte xt_sw_slot, xt_sw_dirty;
unsigned ovl_xt_swap_fetch(void)
{
    unsigned len;
    len = ovl_xt_sw_get();
    ovl_xt_sw_done();
    if (!len) return 0;
    xt_sw_slot = xt_scratch[len];
    xt_sw_dirty = xt_scratch[len + 1];
    return len;
}
#endif

/* STEP 2: make the held hand-off the live scene (room and tree loaded from
 * whatever disk is in, items validated, history reset): XT_F_OK, or a reason
 * and the scene untouched. A refused art load (XT_F_SCENE) keeps the hand-off
 * held, so a Retry - or a later Continue - repeats this step alone; only a
 * scene that cannot be applied at all (XT_F_CORRUPT) is let go. */
int xt_swap_take(void)
{
    unsigned len;
    int e;
    if (!xt_sw_seg && !xt_sw_have) return XT_F_EMPTY;
    if (xt_scr_kind) return XT_F_BUSY;
    len = ovl_xt_sw_get();
    /* the held copy is let go BEFORE the art load claims anything: a load
     * peaks at MEM_OWNER_MAX (8) on its own (HEAP-CLAIMS.md, XMASTREE) */
    ovl_xt_sw_done();
    if (!len) return XT_F_CORRUPT;
    e = xt_scene_apply(xt_scratch, len);
    if (e == XT_R_NOMEDIA || e == XT_R_BADMETA) {
        /* refused, its claims freed: held again from the scratch, which the
         * apply left whole, for the Retry or a Continue */
        xt_sw_seg = os88_mem_claim_p((len + XT_SW_TRAIL + 15) >> 4);
        if (xt_sw_seg) { os88_seg_put(xt_sw_seg, 0, xt_scratch, len + XT_SW_TRAIL); xt_sw_len = len; }
        return XT_F_SCENE;
    }
    if (e) return XT_F_CORRUPT;
    xt_cur_slot = xt_scratch[len];
    if (xt_scratch[len + 1]) xt_saved_rev = (XTWord)(xt_rev + 1);   /* still unsaved */
    return XT_F_OK;
}
