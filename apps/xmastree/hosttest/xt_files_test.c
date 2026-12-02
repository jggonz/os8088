/* Fault injection over the PRODUCTION A/B transport (xt_files.c): every
 * transfer goes to an in-memory disk with ENOSPC, short writes, stale and
 * flipped read-back, read errors, no disk, write protect, missing folder. */
#include "xt_hostlib.h"

#define NF 10                                   /* XMAS1A..XMAS4B, XMASCFGA, XMASCFGB */
static unsigned char disk[NF][1100], backup[NF][1100];
static unsigned dlen[NF], blen[NF];
static int exists_[NF], bexists[NF];
static int ferr_, writes, reads, op_begin, op_end, op_open, op_refuse;
static int f_write, f_read, f_read_on = -1;

static int file_index(const char *n)
{
    static const char *names[NF] = { "XMAS1A.XMS", "XMAS1B.XMS", "XMAS2A.XMS", "XMAS2B.XMS", "XMAS3A.XMS", "XMAS3B.XMS",
                                     "XMAS4A.XMS", "XMAS4B.XMS", "XMASCFGA.DAT", "XMASCFGB.DAT" };
    int i;
    for (i = 0; i < NF; i++) if (!strcmp(n, names[i])) return i;
    fprintf(stderr, "unexpected file name %s\n", n); exit(1);
}
unsigned os88_file_read(const char *name, void *buf, unsigned cap)
{
    int i = file_index(name);
    reads++;
    if (f_read == 1 && (f_read_on < 0 || f_read_on == i)) { ferr_ = OS88_FERR_IO; return 0; }
    if (f_read == 2) { ferr_ = OS88_FERR_NODISK; return 0; }
    if (!exists_[i]) { ferr_ = OS88_FERR_NOENT; return 0; }
    if (dlen[i] > cap) { ferr_ = OS88_FERR_BIG; return 0; }
    memcpy(buf, disk[i], dlen[i]); ferr_ = 0; return dlen[i];
}
int os88_file_write(const char *name, const void *buf, unsigned n)
{
    int i = file_index(name);
    writes++;
    switch (f_write) {
    case 1: exists_[i] = 0; dlen[i] = 0; ferr_ = OS88_FERR_FULL; return -1;            /* ENOSPC: the file is gone */
    case 2: dlen[i] = n / 2; memcpy(disk[i], buf, dlen[i]); exists_[i] = 1; ferr_ = OS88_FERR_IO; return -1;
    case 3: ferr_ = 0; return 0;                                                       /* success that never happened */
    case 5: ferr_ = OS88_FERR_WPROT; return -1;
    case 6: ferr_ = OS88_FERR_NODISK; return -1;
    default: break;
    }
    memcpy(disk[i], buf, n); dlen[i] = n; exists_[i] = 1;
    if (f_write == 4) disk[i][n / 2] ^= 1;                                               /* bit rot after the write */
    ferr_ = 0; return 0;
}
int os88_ferr(void) { return ferr_; }
int os88_fs_op(unsigned hi, unsigned lo)
{
    if (!hi && !lo) { op_end++; op_open--; return 0; }
    if (op_refuse) return -1;
    op_begin++; op_open++;
    return 0;
}

#include "../xt_scene.c"
#include "../xt_undo.c"
#include "../xt_codec.c"
#include "../xt_files.c"

static void disk_save(void) { memcpy(backup, disk, sizeof(disk)); memcpy(blen, dlen, sizeof(dlen)); memcpy(bexists, exists_, sizeof(exists_)); }
static HU void disk_restore(void) { memcpy(disk, backup, sizeof(disk)); memcpy(dlen, blen, sizeof(dlen)); memcpy(exists_, bexists, sizeof(exists_)); }
static void faults_off(void)
{
    f_write = 0; f_read = 0; f_read_on = -1; ferr_ = 0; h_enter_fail = 0; op_refuse = 0;
    h_fail_act = 0; h_fail_meta = 0; xt_readonly = 0; h_noprog = 0;
}
static void wipe(void)
{
    memset(disk, 0, sizeof(disk)); memset(dlen, 0, sizeof(dlen)); memset(exists_, 0, sizeof(exists_));
    writes = reads = op_begin = op_end = op_open = 0; faults_off();
}
static void balanced(void) { CHECK(h_data_depth == 0 && h_prog_depth == 0 && op_open == 0 && op_begin == op_end); }
static void scene(const char *name, int extra)
{
    int i;
    CHECK(xt_scene_start(1, 1, 0) == 0);
    for (i = 0; i < extra; i++) CHECK(xt_cmd_place(20, (XTInt)(40 + 30 * i), 300, (XTByte)(i % 6)) == 0);
    CHECK(xt_cmd_place(25, 300, 100, 1) == 0);
    xt_name_set(name);
}
static unsigned gen_of(int i) { return xt_rd16(disk[i] + 8); }
static void state_is(const char *name, int items)
{
    CHECK(!strcmp(xt_name, name) && xt_nitems == items);
}

static void test_slots(void)
{
    HState a, b;
    wipe(); scene("Alpha", 3);
    CHECK(xt_files_dir() == XT_F_OK && xt_dir_err == 0); balanced();
    CHECK(xt_dir_st[0] == XT_SLOT_EMPTY && xt_dir_st[3] == XT_SLOT_EMPTY && reads == 8);
    CHECK(xt_scene_dirty());
    op_begin = op_end = 0;
    CHECK(xt_files_save_slot(0) == XT_F_OK); balanced();
    CHECK(op_begin == 1 && op_end == 1);                          /* one progress bar for the whole save */
    CHECK(!xt_scene_dirty() && xt_cur_slot == 0 && writes == 1 && exists_[0] && !exists_[1] && gen_of(0) == 1);
    CHECK(xt_files_dir() == XT_F_OK);
    CHECK(xt_dir_st[0] == XT_SLOT_USED && !strcmp(xt_dir_name[0], "Alpha") && xt_dir_room[0] == 1 &&
          xt_dir_tree[0] == 1 && xt_dir_items[0] == 4 && xt_dir_st[1] == XT_SLOT_EMPTY);
    /* generations alternate A, B, A and every save keeps the newest one intact */
    scene("S1", 1); CHECK(xt_files_save_slot(1) == XT_F_OK && gen_of(2) == 1);
    xt_name_set("S2"); CHECK(xt_cmd_place(20, 100, 300, 0) == 0); CHECK(xt_files_save_slot(1) == XT_F_OK && gen_of(3) == 2);
    xt_name_set("S3"); CHECK(xt_cmd_place(20, 140, 300, 0) == 0); CHECK(xt_files_save_slot(1) == XT_F_OK && gen_of(2) == 3 && gen_of(3) == 2);
    balanced();
    /* load takes the newer generation, clears history, leaves the scene clean */
    CHECK(xt_scene_start(2, 2, 0) == 0);
    CHECK(xt_files_load_slot(1) == XT_F_OK); balanced();
    state_is("S3", 4); CHECK(xt_room == 1 && xt_tree == 1 && !xt_scene_dirty() && xt_undo_count() == 0 && xt_cur_slot == 1);
    invariants();
    /* the newest is damaged: load falls back to the older valid one, and the next save replaces the damaged file */
    disk[2][50] ^= 4;
    CHECK(xt_files_dir() == XT_F_OK && xt_dir_st[1] == XT_SLOT_USED && !strcmp(xt_dir_name[1], "S2"));
    CHECK(xt_files_load_slot(1) == XT_F_OK); state_is("S2", 3);
    CHECK(xt_cmd_place(20, 200, 300, 0) == 0); xt_name_set("S4");
    CHECK(xt_files_save_slot(1) == XT_F_OK && gen_of(2) == 3 && gen_of(3) == 2);     /* the damaged A is replaced, B kept */
    CHECK(xt_scene_start(2, 2, 0) == 0 && xt_files_load_slot(1) == XT_F_OK); state_is("S4", 4);
    /* a slot nobody saved */
    st_take(&a);
    CHECK(xt_files_load_slot(3) == XT_F_EMPTY); st_take(&b); CHECK(st_same(&a, &b));
    CHECK(xt_files_load_slot(4) == XT_F_BADARG && xt_files_save_slot(9) == XT_F_BADARG);
    balanced();
}

static void test_faults(void)
{
    int mode, newest, other, r;
    HState a, b;
    unsigned char keep[1100];
    unsigned keeplen;
    static const int want[7] = { 0, XT_F_FULL, XT_F_IO, XT_F_VERIFY, XT_F_VERIFY, XT_F_PROTECT, XT_F_NOMEDIA };
    for (mode = 1; mode <= 6; mode++) {
        wipe(); scene("First", 1);
        CHECK(xt_files_save_slot(0) == XT_F_OK);                            /* gen 1 in A */
        xt_name_set("Newest"); CHECK(xt_cmd_place(20, 100, 300, 0) == 0);
        CHECK(xt_files_save_slot(0) == XT_F_OK);                            /* gen 2 in B */
        newest = 1; other = 0;
        memcpy(keep, disk[newest], dlen[newest]); keeplen = dlen[newest];
        xt_name_set("Unsaved"); CHECK(xt_cmd_place(20, 140, 300, 0) == 0);
        CHECK(xt_scene_dirty());
        st_take(&a); disk_save();
        f_write = mode;
        r = xt_files_save_slot(0); if (r != want[mode]) fprintf(stderr, "mode %d: got %d want %d\n", mode, r, want[mode]);
        CHECK(r == want[mode]); balanced();
        f_write = 0; ferr_ = 0;
        st_take(&b); CHECK(st_same(&a, &b) && xt_scene_dirty());             /* memory intact and still unsaved */
        CHECK(dlen[newest] == keeplen && !memcmp(disk[newest], keep, keeplen) && exists_[newest]);   /* newest generation untouched */
        CHECK(xt_scene_start(2, 2, 0) == 0 && xt_files_load_slot(0) == XT_F_OK); state_is("Newest", 3);
        (void)other;
        /* and it can be retried once the fault is gone */
        scene("Retry", 2);
        CHECK(xt_files_save_slot(0) == XT_F_OK && !xt_scene_dirty());
        CHECK(xt_scene_start(2, 2, 0) == 0 && xt_files_load_slot(0) == XT_F_OK); state_is("Retry", 3);
    }
    /* a read error while looking at the pair aborts before any write */
    wipe(); scene("A", 1); CHECK(xt_files_save_slot(0) == XT_F_OK && xt_files_save_slot(0) == XT_F_OK);
    xt_name_set("B"); writes = 0; f_read = 1;
    CHECK(xt_files_save_slot(0) == XT_F_IO && writes == 0); balanced();
    f_read = 1; f_read_on = 1;                                               /* only the newer file is unreadable */
    CHECK(xt_files_save_slot(0) == XT_F_IO && writes == 0);
    CHECK(xt_files_load_slot(0) == XT_F_IO); balanced();
    f_read = 2; CHECK(xt_files_save_slot(0) == XT_F_NOMEDIA && writes == 0 && xt_files_load_slot(0) == XT_F_NOMEDIA); balanced();
    CHECK(xt_files_dir() == XT_F_NOMEDIA && xt_dir_err == XT_F_NOMEDIA && xt_dir_st[0] == XT_SLOT_BAD); balanced();
    faults_off(); f_read = 1;
    CHECK(xt_files_dir() == XT_F_IO && xt_dir_st[0] == XT_SLOT_BAD); balanced();
    /* read-only (a second instance): every save refused before any transfer */
    wipe(); scene("RO", 1); xt_readonly = 1; writes = reads = 0;
    CHECK(xt_files_save_slot(0) == XT_F_READONLY && xt_files_cfg_save() == XT_F_READONLY && writes == 0 && reads == 0);
    CHECK(xt_scene_dirty()); balanced();
    xt_readonly = 0; CHECK(xt_files_save_slot(0) == XT_F_OK);
    xt_readonly = 1; CHECK(xt_files_load_slot(0) == XT_F_OK);                  /* loading is allowed */
    xt_readonly = 0;
    /* the data folder is missing */
    wipe(); scene("NoDir", 1); h_enter_fail = 1;
    CHECK(xt_files_save_slot(0) == XT_F_NOFOLDER && xt_files_load_slot(0) == XT_F_NOFOLDER && xt_files_dir() == XT_F_NOFOLDER);
    CHECK(xt_files_cfg_save() == XT_F_NOFOLDER && xt_files_cfg_load() == XT_F_NOFOLDER);
    CHECK(xt_dir_err == XT_F_NOFOLDER && reads == 0 && writes == 0 && xt_scene_dirty()); balanced();
    /* qa2-01: a swapped-in content disk. The program-disk check fails: nothing is read or written, nothing is entered */
    wipe(); scene("Swap", 1);
    CHECK(xt_files_save_slot(0) == XT_F_OK && xt_files_cfg_save() == XT_F_OK);
    writes = reads = 0; h_noprog = 1; h_data_depth = 0; h_prog_checks = 0;
    CHECK(xt_files_save_slot(0) == XT_F_NEEDPROG && xt_files_cfg_save() == XT_F_NEEDPROG);
    CHECK(xt_files_load_slot(0) == XT_F_NEEDPROG && xt_files_cfg_load() == XT_F_NEEDPROG);
    CHECK(xt_files_dir() == XT_F_NEEDPROG && xt_dir_err == XT_F_NEEDPROG);
    CHECK(writes == 0 && reads == 0 && h_prog_checks == 5 && op_begin == op_end); balanced();
    xt_cmd_place(20, 100, 300, 0); CHECK(xt_scene_dirty());                 /* a refused save leaves it unsaved */
    CHECK(xt_files_save_slot(0) == XT_F_NEEDPROG && xt_scene_dirty());
    h_noprog = 0; CHECK(xt_files_save_slot(0) == XT_F_OK && !xt_scene_dirty());   /* the program disk is back: it saves */
    /* progress refused: the transfers still work and nothing is left open */
    wipe(); scene("Op", 1); op_refuse = 1;
    CHECK(xt_files_save_slot(0) == XT_F_OK && xt_files_load_slot(0) == XT_F_OK && xt_files_dir() == XT_F_OK); balanced();
}

static void test_wrap_and_damage(void)
{
    unsigned char buf[XT_SCENE_MAX];
    XTWord len;
    int i;
    HState a, b;
    /* generation wrap at 65,535 -> 0 */
    wipe(); scene("W", 1);
    len = xt_scene_encode(buf, sizeof(buf), 65534); memcpy(disk[0], buf, len); dlen[0] = len; exists_[0] = 1;
    len = xt_scene_encode(buf, sizeof(buf), 65535); memcpy(disk[1], buf, len); dlen[1] = len; exists_[1] = 1;
    xt_name_set("Wrapped"); CHECK(xt_cmd_place(20, 100, 300, 0) == 0);
    CHECK(xt_files_save_slot(0) == XT_F_OK);
    CHECK(gen_of(0) == 0 && gen_of(1) == 65535);                              /* A held the older one: A gets generation 0 */
    CHECK(xt_scene_start(2, 2, 0) == 0 && xt_files_load_slot(0) == XT_F_OK); state_is("Wrapped", 3);
    xt_name_set("After"); CHECK(xt_cmd_place(20, 140, 300, 0) == 0);
    CHECK(xt_files_save_slot(0) == XT_F_OK && gen_of(1) == 1 && gen_of(0) == 0);
    CHECK(xt_scene_start(2, 2, 0) == 0 && xt_files_load_slot(0) == XT_F_OK); state_is("After", 4);
    /* both files damaged: nothing usable, a save still goes through */
    wipe(); scene("Dmg", 1); CHECK(xt_files_save_slot(0) == XT_F_OK && xt_files_save_slot(0) == XT_F_OK);
    disk[0][dlen[0] / 2] ^= 1; disk[1][dlen[1] / 2] ^= 1;
    st_take(&a);
    CHECK(xt_files_load_slot(0) == XT_F_CORRUPT); st_take(&b); CHECK(st_same(&a, &b));
    CHECK(xt_files_dir() == XT_F_OK && xt_dir_st[0] == XT_SLOT_BAD);
    CHECK(xt_files_save_slot(0) == XT_F_OK && xt_files_load_slot(0) == XT_F_OK);
    /* a zero-length file, a file too big for any image, a file of another program */
    wipe(); scene("Odd", 1);
    exists_[0] = 1; dlen[0] = 0; CHECK(xt_files_load_slot(0) == XT_F_CORRUPT);
    dlen[0] = 1090; memset(disk[0], 'x', 1090); CHECK(xt_files_load_slot(0) == XT_F_CORRUPT);
    dlen[0] = 40; CHECK(xt_files_load_slot(0) == XT_F_CORRUPT);
    CHECK(xt_files_save_slot(0) == XT_F_OK && gen_of(1) == 1);                /* never overwrote anything useful: goes to the empty B */
    /* an image from a newer version: refused with its own code, never overwritten */
    wipe(); scene("New", 1);
    len = xt_scene_encode(buf, sizeof(buf), 5); put16(buf + 4, 2); put16(buf + len - 2, xt_fletcher16(buf, (XTWord)(len - 2)));
    memcpy(disk[0], buf, len); dlen[0] = len; exists_[0] = 1;
    CHECK(xt_files_load_slot(0) == XT_F_NEWER);
    CHECK(xt_files_dir() == XT_F_OK && xt_dir_st[0] == XT_SLOT_NEWER);
    memcpy(backup[0], disk[0], len);
    CHECK(xt_files_save_slot(0) == XT_F_OK && !memcmp(disk[0], backup[0], len) && gen_of(1) == 6);
    CHECK(xt_scene_start(2, 2, 0) == 0 && xt_files_load_slot(0) == XT_F_OK && xt_room == 1);
    /* a room that cannot be loaded: reads fine, refused as a scene problem, memory intact */
    wipe(); scene("NoRoom", 2); CHECK(xt_files_save_slot(0) == XT_F_OK);
    CHECK(xt_scene_start(2, 2, 0) == 0); CHECK(xt_cmd_place(25, 100, 100, 0) == 0); st_take(&a);
    h_fail_act = 1; CHECK(xt_files_load_slot(0) == XT_F_SCENE); h_fail_act = 0; balanced();
    st_take(&b); CHECK(st_same(&a, &b));
    /* a staged prompt owns the scratch: no transfer at all */
    reads = writes = 0;
    CHECK(xt_stage_tree(2) == 0);
    CHECK(xt_files_save_slot(0) == XT_F_BUSY && xt_files_load_slot(0) == XT_F_BUSY && xt_files_dir() == XT_F_BUSY);
    CHECK(xt_files_cfg_save() == XT_F_BUSY && xt_files_cfg_load() == XT_F_BUSY && reads == 0 && writes == 0);
    xt_stage_cancel();
    /* a full scene: the largest image fits the transfer buffer */
    wipe(); CHECK(xt_scene_start(1, 1, 0) == 0);
    for (i = 0; i < XT_ITEMS_MAX; i++) CHECK(xt_cmd_place(20, (XTInt)(4 + 3 * i), 300, (XTByte)(i % 6)) == 0);
    xt_name_set("Full"); CHECK(xt_files_save_slot(2) == XT_F_OK && dlen[4] == XT_SCENE_MAX);
    CHECK(xt_scene_start(2, 2, 0) == 0 && xt_files_load_slot(2) == XT_F_OK && xt_nitems == XT_ITEMS_MAX);
    invariants();
}

static void test_cfg(void)
{
    wipe(); xt_cfg_defaults();
    CHECK(xt_files_cfg_load() == XT_F_EMPTY && xt_cfg[XT_CFG_MUSIC] == 1); balanced();
    xt_cfg[XT_CFG_ROUTE] = 2; xt_cfg[XT_CFG_TRACK] = 5;
    CHECK(xt_files_cfg_save() == XT_F_OK && exists_[8] && !exists_[9] && gen_of(8) == 1 && dlen[8] == XT_CFG_IMG_LEN);
    xt_cfg[XT_CFG_ROUTE] = 3; xt_cfg[XT_CFG_TRACK] = 6;
    CHECK(xt_files_cfg_save() == XT_F_OK && gen_of(9) == 2);
    xt_cfg[XT_CFG_ROUTE] = 4; xt_cfg[XT_CFG_TRACK] = 7;
    CHECK(xt_files_cfg_save() == XT_F_OK && gen_of(8) == 3);
    xt_cfg_defaults();
    CHECK(xt_files_cfg_load() == XT_F_OK && xt_cfg[XT_CFG_ROUTE] == 4 && xt_cfg[XT_CFG_TRACK] == 7);
    disk[8][12] ^= 1;                                                          /* newest damaged: the older one */
    xt_cfg_defaults();
    CHECK(xt_files_cfg_load() == XT_F_OK && xt_cfg[XT_CFG_ROUTE] == 3 && xt_cfg[XT_CFG_TRACK] == 6);
    f_write = 1; xt_cfg[XT_CFG_ROUTE] = 1;
    CHECK(xt_files_cfg_save() == XT_F_FULL); f_write = 0;
    xt_cfg_defaults(); CHECK(xt_files_cfg_load() == XT_F_OK && xt_cfg[XT_CFG_ROUTE] == 3);
    disk[9][12] ^= 1; xt_cfg_defaults();
    CHECK(xt_files_cfg_load() == XT_F_CORRUPT && xt_cfg[XT_CFG_MUSIC] == 1 && xt_cfg[XT_CFG_ROUTE] == 0);   /* defaults, with the reason */
    balanced();
    /* settings never touch a scene */
    scene("Keep", 2); CHECK(xt_files_cfg_save() == XT_F_OK && xt_scene_dirty() && xt_nitems == 3);
}

int main(void)
{
    test_slots();
    test_faults();
    test_wrap_and_damage();
    test_cfg();
    printf("xt_files_test: %u fault/roundtrip checks ok\n", checks);
    return 0;
}
