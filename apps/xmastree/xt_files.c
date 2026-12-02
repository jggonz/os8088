/* APPDATA transport for scene slots and the settings pair: Boratype's A/B
 * shape (apps/boratype/bt_files.c). XMASTREE-SPEC 10.1-10.4.
 *
 * Slot n is XMAS<n>A.XMS / XMAS<n>B.XMS (n = 1..4); settings are
 * XMASCFGA.DAT / XMASCFGB.DAT. Load takes the valid file with the newer
 * generation. Save reads both, writes the file that does NOT hold the newest
 * valid generation, reads it back and verifies it; on any failure the older
 * generation is untouched and the in-memory scene is unchanged and still
 * unsaved. Folder bracketing: xt_data_enter()/xt_data_back() wrap only the
 * file transfers; the room/tree activation (which reads packs from the
 * launch folder) always runs AFTER xt_data_back(). One file operation is one
 * progress bar (os88_fs_op). The 1,280-byte xt_scratch is the I/O buffer, so
 * every call refuses with XT_F_BUSY while a prompt holds it staged. */
#include "xt_scene.h"

#ifdef XT_HOST
unsigned os88_file_read(const char *name, void *buf, unsigned cap);
int os88_file_write(const char *name, const void *buf, unsigned count);
int os88_ferr(void);
int os88_fs_op(unsigned bytes_hi, unsigned bytes_lo);
#ifndef OS88_FERR_NODISK
#define OS88_FERR_NODISK 1
#define OS88_FERR_IO 2
#define OS88_FERR_NOENT 4
#define OS88_FERR_FULL 6
#define OS88_FERR_DIRFULL 7
#define OS88_FERR_PROT 8
#define OS88_FERR_WPROT 9
#define OS88_FERR_BIG 10
#endif
#endif

#ifndef XT_HOST
/* qa2-01: the volume in the drive may not be the program's. Before any transfer stand in
 * the launch folder (goto_q_mark re-mounts) and look for this package's OWN file: a read
 * with a 1-byte cap answers FERR_BIG when the file exists and NOENT when it does not. */
#ifndef XT_PROG_NAME
#ifdef XC_H_INCLUDED
#define XT_PROG_NAME "XMASCGA.O88"
#else
#define XT_PROG_NAME "XMASTREE.O88"
#endif
#endif
extern struct os88_place xt_home;
static struct os88_place xt_fp_back;
static XTByte xt_fp_probe[2];
int xt_prog_enter(void)
{
    os88_file_here(&xt_fp_back);
    if (os88_file_goto_q_mark(xt_home.clus, xt_home.vol) == 0) {
        (void)os88_file_read(XT_PROG_NAME, xt_fp_probe, 1);
        if (os88_ferr() == OS88_FERR_BIG) return 0;
    }
    os88_file_goto_q_mark(xt_fp_back.clus, xt_fp_back.vol);
    return XT_F_NEEDPROG;
}
void xt_prog_back(void) { os88_file_goto_q_mark(xt_fp_back.clus, xt_fp_back.vol); }
#endif

#define XT_IO_CAP 1060          /* >= XT_SCENE_MAX (1,058) */
#define XT_FS_EMPTY 0
#define XT_FS_BAD 1
#define XT_FS_OK 2
#define XT_FS_NEWER 3
#define XT_FS_IOERR 4

XTByte xt_dir_st[XT_SLOTS];
char xt_dir_name[XT_SLOTS][XT_NAME_LEN];
XTByte xt_dir_room[XT_SLOTS], xt_dir_tree[XT_SLOTS], xt_dir_items[XT_SLOTS];
XTByte xt_dir_err;
XTByte xt_cur_slot = 255;
static char xt_fnm[14];
static XTByte xt_fst[2], xt_fhard;
static XTWord xt_fgen[2], xt_flen;
static char xt_fn_name[2][XT_NAME_LEN];
static XTByte xt_fn_room[2], xt_fn_tree[2], xt_fn_cnt[2];

static void xt_setname(XTWord kind, XTWord n, XTWord ab)
{
    static const char sc[] = "XMAS1A.XMS";
    static const char cf[] = "XMASCFGA.DAT";
    XTWord i;
    if (kind) { for (i = 0; i < 13; i++) xt_fnm[i] = cf[i]; xt_fnm[7] = (char)('A' + ab); }
    else { for (i = 0; i < 11; i++) xt_fnm[i] = sc[i]; xt_fnm[4] = (char)('1' + n); xt_fnm[5] = (char)('A' + ab); }
}

/* a FERR as a result code; reads of a missing file are XT_F_EMPTY */
static XTByte xt_fmap(int fe)
{
    switch (fe) {
    case 0: return XT_F_OK;
    case OS88_FERR_NODISK: return XT_F_NOMEDIA;
    case OS88_FERR_NOENT: return XT_F_EMPTY;
    case OS88_FERR_FULL: case OS88_FERR_DIRFULL: return XT_F_FULL;
    case OS88_FERR_PROT: case OS88_FERR_WPROT: return XT_F_PROTECT;
    case OS88_FERR_BIG: return XT_F_CORRUPT;
    default: return XT_F_IO;
    }
}

/* the program disk, then a fresh walk to SYSTEM/APPDATA; xt_fleave undoes both */
static int xt_fenter(void)
{
    int r;
    xt_mus_hold();                      /* the radio pauses before the first disk call (qa3-09) */
    r = xt_prog_enter();
    if (r) { xt_mus_owe(); return r; }
    if (xt_data_enter() != 0) { xt_prog_back(); xt_mus_owe(); return XT_F_NOFOLDER; }
    return 0;
}
static void xt_fleave(void) { xt_data_back(); xt_prog_back(); xt_mus_owe(); }

static int xt_opbegin(XTWord transfers)
{
    return os88_fs_op(0, (unsigned)(transfers * XT_IO_CAP)) == 0;
}

/* Read one pair member into xt_scratch and classify it. */
static XTByte xt_rdfile(XTWord kind, XTWord n, XTWord ab)
{
    XTWord len, i;
    XTByte code;
    int fe, r;
    xt_setname(kind, n, ab);
    len = (XTWord)os88_file_read(xt_fnm, xt_scratch, XT_IO_CAP);
    fe = os88_ferr();
    xt_flen = len;
    xt_fgen[ab] = 0;
    if (fe) {
        code = xt_fmap(fe);
        if (code == XT_F_EMPTY) return XT_FS_EMPTY;
        if (code == XT_F_CORRUPT) return XT_FS_BAD;          /* bigger than any image of ours */
        xt_fhard = code;
        return XT_FS_IOERR;
    }
    if (len == 0) return XT_FS_BAD;
    r = kind ? xt_cfg_check(xt_scratch, len) : xt_scene_check(xt_scratch, len);
    if (r == XT_E_NEWER) { xt_fgen[ab] = xt_img_gen(xt_scratch); return XT_FS_NEWER; }
    if (r) return XT_FS_BAD;
    xt_fgen[ab] = xt_img_gen(xt_scratch);
    if (!kind) {
        for (i = 0; i < XT_NAME_LEN; i++) xt_fn_name[ab][i] = (char)xt_scratch[14 + i];
        xt_fn_room[ab] = xt_scratch[10]; xt_fn_tree[ab] = xt_scratch[11]; xt_fn_cnt[ab] = xt_scratch[30];
    }
    return XT_FS_OK;
}

/* Read A then B: states in xt_fst, generations in xt_fgen; leaves B in the
 * scratch. A read that failed for a reason other than "no such file" aborts
 * (an unreadable file might be the newest one). */
static int xt_scan(XTWord kind, XTWord n)
{
    XTWord ab;
    for (ab = 0; ab < 2; ab++) {
        xt_fst[ab] = xt_rdfile(kind, n, ab);
        if (xt_fst[ab] == XT_FS_IOERR) return xt_fhard;
    }
    return XT_F_OK;
}

/* 0/1 = which file holds the newest generation among `ok`-class files, -1 none */
static int xt_newest(int readable_only)
{
    int va = xt_fst[0] == XT_FS_OK || (!readable_only && xt_fst[0] == XT_FS_NEWER);
    int vb = xt_fst[1] == XT_FS_OK || (!readable_only && xt_fst[1] == XT_FS_NEWER);
    if (va && vb) return xt_gen_newer(xt_fgen[1], xt_fgen[0]) ? 1 : 0;
    if (va) return 0;
    if (vb) return 1;
    return -1;
}

static XTByte xt_why_none(void)
{
    if (xt_fst[0] == XT_FS_NEWER || xt_fst[1] == XT_FS_NEWER) return XT_F_NEWER;
    if (xt_fst[0] == XT_FS_BAD || xt_fst[1] == XT_FS_BAD) return XT_F_CORRUPT;
    return XT_F_EMPTY;
}

/* ------------------------------------------------------------- directory */
int xt_files_dir(void)
{
    XTWord n, i;
    int op, r, w;
    if (xt_scr_kind) return XT_F_BUSY;
    for (n = 0; n < XT_SLOTS; n++) {
        xt_dir_st[n] = XT_SLOT_EMPTY; xt_dir_name[n][0] = 0;
        xt_dir_room[n] = 0; xt_dir_tree[n] = 0; xt_dir_items[n] = 0;
    }
    xt_dir_err = 0;
    r = xt_fenter();
    if (r) { xt_dir_err = (XTByte)r; return r; }
    op = xt_opbegin(8);
    for (n = 0; n < XT_SLOTS; n++) {
        r = xt_scan(0, n);
        if (r != XT_F_OK) {
            xt_dir_st[n] = XT_SLOT_BAD;
            if (!xt_dir_err) xt_dir_err = (XTByte)r;
            if (r == XT_F_NOMEDIA) break;
            continue;
        }
        w = xt_newest(1);
        if (w >= 0) {
            xt_dir_st[n] = XT_SLOT_USED;
            for (i = 0; i < XT_NAME_LEN; i++) xt_dir_name[n][i] = xt_fn_name[w][i];
            xt_dir_room[n] = xt_fn_room[w]; xt_dir_tree[n] = xt_fn_tree[w]; xt_dir_items[n] = xt_fn_cnt[w];
        } else {
            r = xt_why_none();
            xt_dir_st[n] = r == XT_F_NEWER ? XT_SLOT_NEWER : r == XT_F_CORRUPT ? XT_SLOT_BAD : XT_SLOT_EMPTY;
        }
    }
    xt_fleave();
    if (op) os88_fs_op(0, 0);
    return xt_dir_err;
}

/* ------------------------------------------------------------------ load */
/* Common load: leaves the validated image of the newest readable file in the
 * scratch (length in xt_flen) with the data folder already left. */
static int xt_load_image(XTWord kind, XTWord n)
{
    int op, r, w;
    if (xt_scr_kind) return XT_F_BUSY;
    r = xt_fenter();
    if (r) return r;
    op = xt_opbegin(2);
    r = xt_scan(kind, n);
    if (r == XT_F_OK) {
        w = xt_newest(1);
        if (w < 0) r = xt_why_none();
        else if (w == 0 && xt_rdfile(kind, n, 0) != XT_FS_OK) r = XT_F_IO;  /* B was in the scratch */
    }
    xt_fleave();
    if (op) os88_fs_op(0, 0);
    return r;
}

int xt_files_load_slot(XTWord slot)
{
    int r, e;
    if (slot >= XT_SLOTS) return XT_F_BADARG;
    r = xt_load_image(0, slot);
    if (r) return r;
    e = xt_scene_apply(xt_scratch, xt_flen);
    if (e) return e == XT_R_NOMEDIA || e == XT_R_BADMETA ? XT_F_SCENE : XT_F_CORRUPT;
    xt_cur_slot = (XTByte)slot;
    return XT_F_OK;
}

int xt_files_cfg_load(void)
{
    int r;
    xt_cfg_defaults();
    r = xt_load_image(1, 0);
    if (r) return r;
    xt_cfg_apply(xt_scratch);
    return XT_F_OK;
}

/* ------------------------------------------------------------------ save */
static int xt_save(XTWord kind, XTWord n)
{
    XTWord len, gen, sum, got;
    int op, r, w, fe, target, ok;
    if (xt_readonly) return XT_F_READONLY;
    if (xt_scr_kind) return XT_F_BUSY;
    r = xt_fenter();
    if (r) return r;
    op = xt_opbegin(4);
    r = xt_scan(kind, n);
    if (r == XT_F_OK) {
        w = xt_newest(0);
        gen = w < 0 ? 1 : (XTWord)(xt_fgen[w] + 1);
        target = w < 0 ? 0 : 1 - w;
        if (w < 0 && xt_fst[0] != XT_FS_EMPTY && xt_fst[1] == XT_FS_EMPTY) target = 1;  /* keep a damaged A to look at */
        len = kind ? xt_cfg_encode(xt_scratch, XT_IO_CAP, gen) : xt_scene_encode(xt_scratch, XT_IO_CAP, gen);
        if (!len) r = XT_F_IO;
        else {
            sum = xt_rd16(xt_scratch + len - 2);
            xt_setname(kind, n, (XTWord)target);
            if (os88_file_write(xt_fnm, xt_scratch, len) != 0) {
                r = xt_fmap(os88_ferr());
                if (r == XT_F_OK || r == XT_F_EMPTY || r == XT_F_CORRUPT) r = XT_F_IO;
            } else {
                got = (XTWord)os88_file_read(xt_fnm, xt_scratch, XT_IO_CAP);
                fe = os88_ferr();
                ok = !fe && got == len && xt_rd16(xt_scratch + 8) == gen &&
                     xt_rd16(xt_scratch + len - 2) == sum &&
                     xt_fletcher16(xt_scratch, (XTWord)(len - 2)) == sum;
                r = ok ? XT_F_OK : (fe ? xt_fmap(fe) : XT_F_VERIFY);
                if (r == XT_F_EMPTY || r == XT_F_CORRUPT) r = XT_F_VERIFY;
            }
        }
    }
    xt_fleave();
    if (op) os88_fs_op(0, 0);
    if (r == XT_F_OK && !kind) { xt_scene_mark_saved(); xt_cur_slot = (XTByte)n; }
    return r;
}

int xt_files_save_slot(XTWord slot)
{
    if (slot >= XT_SLOTS) return XT_F_BADARG;
    if (!xt_room || !xt_tree) return XT_F_BADARG;
    return xt_save(0, slot);
}

int xt_files_cfg_save(void) { return xt_save(1, 0); }
