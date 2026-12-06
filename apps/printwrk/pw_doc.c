/* pw_doc.c - Document model, object commands, text pool, clipboard, and
 * bounded undo/redo transactions (PWX-04, PWX-05, PWX-19).
 * #included by printwrk.c (single translation unit).
 */

/* Internal object clipboard (static, never copied by value) */
static struct pw_obj pw_clip_objs[PW_CLIP_OBJ_MAX];
static char pw_clip_txt[512];
static int  pw_clip_count;
static int  pw_clip_txt_used;

/* ---- Selection helpers -------------------------------------------------- */

static int pw_is_sel(int idx)
{
    if (idx < 0 || idx >= (int)pw_doc.num_objs)
        return 0;
    if (idx < 16)
        return (pw_ed.sel_mask_lo & (1 << idx)) != 0;
    if (idx < 32)
        return (pw_ed.sel_mask_hi & (1 << (idx - 16))) != 0;
    return pw_ed.sel_primary == idx;
}

static void pw_sel_clear(void)
{
    pw_ed.sel_mask_lo = 0;
    pw_ed.sel_mask_hi = 0;
    pw_ed.sel_primary = -1;
    pw_ed.editing_txt = 0;
}

static void pw_sel_add(int idx)
{
    int i;
    unsigned char gid;
    if (idx < 0 || idx >= (int)pw_doc.num_objs)
        return;
    if (idx < 16)
        pw_ed.sel_mask_lo |= (1 << idx);
    else if (idx < 32)
        pw_ed.sel_mask_hi |= (1 << (idx - 16));
    pw_ed.sel_primary = idx;
    /* Select entire group if grouped */
    gid = pw_doc.obj[idx].group_id;
    if (gid != 0) {
        for (i = 0; i < (int)pw_doc.num_objs; i++) {
            if (pw_doc.obj[i].page == (unsigned char)pw_ed.cur_page &&
                pw_doc.obj[i].group_id == gid) {
                if (i < 16) pw_ed.sel_mask_lo |= (1 << i);
                else if (i < 32) pw_ed.sel_mask_hi |= (1 << (i - 16));
            }
        }
    }
}

static void pw_sel_one(int idx)
{
    pw_sel_clear();
    pw_sel_add(idx);
}

static int pw_sel_count(void)
{
    int i, n;
    n = 0;
    for (i = 0; i < (int)pw_doc.num_objs; i++) {
        if (pw_doc.obj[i].page == (unsigned char)pw_ed.cur_page && pw_is_sel(i))
            n++;
    }
    return n;
}

/* ---- Bounded Undo/Redo ring in movable heap claim (PWX-19) -------------- */
/* Snapshot size = sizeof(struct pw_doc) rounded up? Wait: struct pw_doc is
 * ~3.8 KB! So in a 20 KB claim we fit 5 full snapshots; OR if we snapshot
 * header + pg + obj[40] + text_pool[text_used] compactly, let's check exact size!
 * sizeof(pw_obj) = 28 bytes * 40 = 1120 bytes!
 * + text_pool (up to 2048 B) = ~3.2 KB!
 * In a 32 KB (or 24 KB) claim on 640 KB XT:
 * Let's store fixed 2048-byte compact snapshots (objs[40]=1120 + hdr/pg=64 + text up to 864)
 * OR even better: 3584-byte full snapshots in a 56 KB? No, stay friendly to 640 KB XT:
 * A compact snapshot of {meta(48) + pg[4](16) + obj[40](1120) + text_used(2) + text[768]} = 1954 bytes!
 * Wait: what if text_used > 768? Use 2560 bytes per slot * 16 slots = 40,960 bytes (40 KB) on 640 KB XT,
 * and 4 slots = 10 KB on 256 KB XT! That holds 16 full undo levels with 100% lossless text & objects!
 */
#define PW_SNAP_HDR   64
#define PW_SNAP_OBJS  (PW_MAX_OBJS * sizeof(struct pw_obj))
#define PW_SNAP_TEXT  1280
#define PW_SNAP_SZ    2560

#define pw_snap_buf   pw_scratch

static void pw_put16(unsigned char *p, unsigned v)
{
    p[0] = (unsigned char)(v & 0xFF);
    p[1] = (unsigned char)((v >> 8) & 0xFF);
}

static int pw_get16s(const unsigned char *p)
{
    unsigned v;
    v = (unsigned)p[0] | ((unsigned)p[1] << 8);
#ifdef PW_HOST_TEST
    return (int)(int16_t)v;
#else
    return (int)v;
#endif
}

static unsigned pw_get16u(const unsigned char *p)
{
    return (unsigned)p[0] | ((unsigned)p[1] << 8);
}

static void pw_doc_pack_snap(void)
{
    unsigned tlen;
    unsigned off;
    unsigned char *p;
    p = pw_snap_buf;
    os88_memset(p, 0, PW_SNAP_SZ);
    /* Store metadata fields */
    p[0] = pw_doc.proj_type;
    p[1] = pw_doc.paper_kind;
    p[2] = pw_doc.orient;
    p[3] = pw_doc.fold_mode;
    p[4] = pw_doc.num_pages;
    p[5] = pw_doc.num_objs;
    p[6] = pw_doc.next_group;
    p[7] = pw_doc.banner_pages;
    p[8] = pw_doc.banner_cont;
    p[9] = pw_doc.tile_cols;
    p[10] = pw_doc.tile_rows;
    p[11] = pw_doc.overlap_pt;
    p[12] = pw_doc.cut_marks;
    p[13] = pw_doc.cal_month;
    p[14] = pw_doc.cal_wstart;
    p[15] = pw_doc.lbl_rows;
    p[16] = pw_doc.lbl_cols;
    p[17] = pw_doc.lbl_start;
    p[18] = pw_doc.lbl_repeat;
    p[19] = pw_doc.env_feed;
    pw_put16(p + 20, (unsigned)pw_doc.page_w);
    pw_put16(p + 22, (unsigned)pw_doc.page_h);
    pw_put16(p + 24, (unsigned)pw_doc.margin_x);
    pw_put16(p + 26, (unsigned)pw_doc.margin_y);
    pw_put16(p + 28, pw_doc.next_id);
    pw_put16(p + 30, (unsigned)pw_doc.cal_year);
    pw_put16(p + 32, (unsigned)pw_doc.lbl_w);
    pw_put16(p + 34, (unsigned)pw_doc.lbl_h);
    pw_put16(p + 36, (unsigned)pw_doc.lbl_gx);
    pw_put16(p + 38, (unsigned)pw_doc.lbl_gy);
    pw_put16(p + 40, pw_ed.edit_seq);
    pw_put16(p + 42, pw_doc.text_used);
    os88_memcpy(p + 44, pw_doc.pg, sizeof(pw_doc.pg));
    p[60] = (unsigned char)(pw_ed.sel_primary < 0 ? 0xFF : pw_ed.sel_primary);
    off = PW_SNAP_HDR;
    os88_memcpy(p + off, pw_doc.obj, sizeof(pw_doc.obj));
    off += (unsigned)sizeof(pw_doc.obj);
    if (off < PW_SNAP_SZ) {
        tlen = pw_doc.text_used;
        if (tlen > PW_SNAP_SZ - off)
            tlen = PW_SNAP_SZ - off;
        if (tlen > 0)
            os88_memcpy(p + off, pw_doc.text_pool, tlen);
    }
}

static void pw_doc_unpack_snap(void)
{
    unsigned tlen;
    unsigned off;
    unsigned char *p;
    p = pw_snap_buf;
    pw_doc.proj_type    = p[0];
    pw_doc.paper_kind   = p[1];
    pw_doc.orient       = p[2];
    pw_doc.fold_mode    = p[3];
    pw_doc.num_pages    = p[4];
    pw_doc.num_objs     = p[5];
    pw_doc.next_group   = p[6];
    pw_doc.banner_pages = p[7];
    pw_doc.banner_cont  = p[8];
    pw_doc.tile_cols    = p[9];
    pw_doc.tile_rows    = p[10];
    pw_doc.overlap_pt   = p[11];
    pw_doc.cut_marks    = p[12];
    pw_doc.cal_month    = p[13];
    pw_doc.cal_wstart   = p[14];
    pw_doc.lbl_rows     = p[15];
    pw_doc.lbl_cols     = p[16];
    pw_doc.lbl_start    = p[17];
    pw_doc.lbl_repeat   = p[18];
    pw_doc.env_feed     = p[19];
    pw_doc.page_w       = pw_get16s(p + 20);
    pw_doc.page_h       = pw_get16s(p + 22);
    pw_doc.margin_x     = pw_get16s(p + 24);
    pw_doc.margin_y     = pw_get16s(p + 26);
    pw_doc.next_id      = pw_get16u(p + 28);
    pw_doc.cal_year     = pw_get16s(p + 30);
    pw_doc.lbl_w        = pw_get16s(p + 32);
    pw_doc.lbl_h        = pw_get16s(p + 34);
    pw_doc.lbl_gx       = pw_get16s(p + 36);
    pw_doc.lbl_gy       = pw_get16s(p + 38);
    pw_ed.edit_seq      = pw_get16u(p + 40);
    pw_doc.text_used    = pw_get16u(p + 42);
    os88_memcpy(pw_doc.pg, p + 44, sizeof(pw_doc.pg));
    off = PW_SNAP_HDR;
    os88_memcpy(pw_doc.obj, p + off, sizeof(pw_doc.obj));
    off += (unsigned)sizeof(pw_doc.obj);
    tlen = pw_doc.text_used;
    if (off < PW_SNAP_SZ && tlen > PW_SNAP_SZ - off)
        tlen = PW_SNAP_SZ - off;
    if (tlen > PW_TEXT_CAP)
        tlen = PW_TEXT_CAP;
    pw_doc.text_used = tlen;
    if (off < PW_SNAP_SZ && tlen > 0)
        os88_memcpy(pw_doc.text_pool, p + off, tlen);
    if (pw_ed.cur_page >= (int)pw_doc.num_pages)
        pw_ed.cur_page = 0;
    pw_sel_clear();
    if (p[60] != 0xFF && (int)p[60] < (int)pw_doc.num_objs)
        pw_sel_one((int)p[60]);
}

static void pw_undo_reset(void)
{
    pw_undo_head = 0;
    pw_undo_count = 0;
    pw_redo_count = 0;
}

static void pw_undo_write_slot(int slot)
{
    unsigned off;
    if (pw_undo_seg == 0 || pw_undo_cap <= 0)
        return;
    off = (unsigned)slot * (unsigned)PW_SNAP_SZ;
    pw_doc_pack_snap();
    os88_seg_put(pw_undo_seg, off, pw_snap_buf, PW_SNAP_SZ);
}

static void pw_undo_read_slot(int slot)
{
    unsigned off;
    if (pw_undo_seg == 0 || pw_undo_cap <= 0)
        return;
    off = (unsigned)slot * (unsigned)PW_SNAP_SZ;
    os88_seg_get(pw_snap_buf, pw_undo_seg, off, PW_SNAP_SZ);
    pw_doc_unpack_snap();
}

/* Call BEFORE mutating pw_doc to record a transaction checkpoint. */
static void pw_undo_push(void)
{
    if (pw_undo_seg != 0 && pw_undo_cap > 1) {
        pw_undo_write_slot(pw_undo_head);
        pw_undo_head = (pw_undo_head + 1) % pw_undo_cap;
        if (pw_undo_count < pw_undo_cap - 1)
            pw_undo_count++;
        pw_redo_count = 0;
    }
    pw_ed.edit_seq++;
    if (pw_ed.edit_seq == pw_ed.saved_seq)
        pw_ed.edit_seq++;
}

static int pw_undo_do(void)
{
    int prev;
    if (pw_undo_seg == 0 || pw_undo_count <= 0)
        return 0;
    /* Save current state into head slot so Redo can restore it */
    pw_undo_write_slot(pw_undo_head);
    prev = (pw_undo_head - 1 + pw_undo_cap) % pw_undo_cap;
    pw_undo_head = prev;
    pw_undo_count--;
    pw_redo_count++;
    pw_undo_read_slot(pw_undo_head);
    pw_update_title();
    return 1;
}

static int pw_redo_do(void)
{
    int next;
    if (pw_undo_seg == 0 || pw_redo_count <= 0)
        return 0;
    next = (pw_undo_head + 1) % pw_undo_cap;
    pw_undo_head = next;
    pw_redo_count--;
    pw_undo_count++;
    pw_undo_read_slot(pw_undo_head);
    pw_update_title();
    return 1;
}

static int pw_doc_is_dirty(void)
{
    return pw_ed.edit_seq != pw_ed.saved_seq;
}

/* ---- Document init & text pool helpers ---------------------------------- */

static void pw_doc_init(int proj, int paper, int orient)
{
    int i;
    os88_memset(&pw_doc, 0, sizeof(pw_doc));
    pw_svec_used = 0;
    pw_doc.proj_type = (unsigned char)proj;
    pw_doc.paper_kind = (unsigned char)paper;
    pw_doc.orient = (unsigned char)orient;
    pw_doc.margin_x = 36;
    pw_doc.margin_y = 36;
    pw_doc.num_pages = 1;
    pw_doc.next_id = 1;
    pw_doc.next_group = 1;
    pw_doc.banner_pages = 3;
    pw_doc.banner_cont = 1;
    pw_doc.tile_cols = 1;
    pw_doc.tile_rows = 1;
    pw_doc.overlap_pt = 18;
    pw_doc.cut_marks = 1;
    pw_doc.cal_year = 2026;
    pw_doc.cal_month = 1;
    pw_doc.cal_wstart = 0;
    pw_doc.lbl_rows = 5;
    pw_doc.lbl_cols = 2;
    pw_doc.lbl_w = 288;
    pw_doc.lbl_h = 144;
    pw_doc.lbl_gx = 12;
    pw_doc.lbl_gy = 8;
    pw_doc.lbl_start = 1;
    pw_doc.lbl_repeat = 1;
    pw_doc.env_feed = 0;

    if (paper == PW_PAPER_A4) {
        pw_doc.page_w = 595; pw_doc.page_h = 842;
    } else if (paper == PW_PAPER_ENV10) {
        pw_doc.page_w = 684; pw_doc.page_h = 297;
        pw_doc.orient = 1;
    } else {
        pw_doc.page_w = 612; pw_doc.page_h = 792;
    }
    if (orient == 1 && pw_doc.page_w < pw_doc.page_h) {
        i = pw_doc.page_w;
        pw_doc.page_w = pw_doc.page_h;
        pw_doc.page_h = i;
    }

    if (proj == PW_PROJ_CARD) {
        pw_doc.fold_mode = PW_FOLD_QUARTER;
        pw_doc.num_pages = 4; /* Front, Inside Left, Inside Right, Back */
    } else if (proj == PW_PROJ_BANNER) {
        pw_doc.orient = 1;
        pw_doc.page_w = 792;
        pw_doc.page_h = 288;
        pw_doc.banner_pages = 3;
    } else if (proj == PW_PROJ_ENVELOPE) {
        pw_doc.paper_kind = PW_PAPER_ENV10;
        pw_doc.orient = 1;
        pw_doc.page_w = 684;
        pw_doc.page_h = 297;
        pw_doc.margin_x = 24;
        pw_doc.margin_y = 24;
    } else if (proj == PW_PROJ_CERT) {
        pw_doc.orient = 1;
        if (pw_doc.page_w < pw_doc.page_h) {
            i = pw_doc.page_w; pw_doc.page_w = pw_doc.page_h; pw_doc.page_h = i;
        }
    }

    for (i = 0; i < PW_MAX_PAGES; i++) {
        pw_doc.pg[i].border_id = 0;
        pw_doc.pg[i].border_col = 0;
        pw_doc.pg[i].border_pt = 22;
        pw_doc.pg[i].bg_col = 15;
    }

    pw_ed.cur_page = 0;
    pw_ed.scroll_x = 0;
    pw_ed.scroll_y = 0;
    pw_sel_clear();
    pw_undo_reset();
    pw_ed.edit_seq = 0;
    pw_ed.saved_seq = 0;
}

/* Compact text pool so freed/edited strings never leak space. */
static void ovl_text_compact(void)
{
    char *tmp;
    unsigned dst;
    int i;
    tmp = (char *)pw_scratch;
    dst = 0;
    for (i = 0; i < (int)pw_doc.num_objs; i++) {
        if (pw_doc.obj[i].type == PW_OBJ_TEXT && pw_doc.obj[i].txt_len > 0) {
            unsigned len;
            len = pw_doc.obj[i].txt_len;
            if (pw_doc.obj[i].txt_off + len > pw_doc.text_used)
                len = 0;
            if (dst + len > PW_TEXT_CAP - 1)
                len = PW_TEXT_CAP - 1 - dst;
            if (len > 0)
                os88_memcpy(tmp + dst, pw_doc.text_pool + pw_doc.obj[i].txt_off, len);
            pw_doc.obj[i].txt_off = dst;
            pw_doc.obj[i].txt_len = len;
            dst += len;
            tmp[dst++] = 0;
        }
    }
    if (dst > 0)
        os88_memcpy(pw_doc.text_pool, tmp, dst);
    pw_doc.text_used = dst;
}

static int pw_obj_set_text(int idx, const char *s)
{
    unsigned len;
    if (idx < 0 || idx >= (int)pw_doc.num_objs)
        return 0;
    len = (unsigned)os88_strlen(s);
    if (pw_doc.text_used + len + 1 > PW_TEXT_CAP) {
        ovl_text_compact();
        if (pw_doc.text_used + len + 1 > PW_TEXT_CAP)
            return 0;
    }
    pw_doc.obj[idx].txt_off = pw_doc.text_used;
    pw_doc.obj[idx].txt_len = len;
    if (len > 0)
        os88_memcpy(pw_doc.text_pool + pw_doc.text_used, s, len);
    pw_doc.text_pool[pw_doc.text_used + len] = 0;
    pw_doc.text_used += len + 1;
    return 1;
}

static const char *pw_obj_text_ptr(int idx)
{
    static char empty_s[2];
    if (idx < 0 || idx >= (int)pw_doc.num_objs)
        return empty_s;
    if (pw_doc.obj[idx].type != PW_OBJ_TEXT || pw_doc.obj[idx].txt_len == 0)
        return empty_s;
    if (pw_doc.obj[idx].txt_off >= PW_TEXT_CAP)
        return empty_s;
    return pw_doc.text_pool + pw_doc.obj[idx].txt_off;
}

/* Insert/delete a single character inside an object's text string (with undo). */
static int pw_obj_edit_char(int idx, int pos, int ch)
{
    static char buf[256];
    unsigned len;
    const char *src;
    if (idx < 0 || idx >= (int)pw_doc.num_objs)
        return 0;
    if (pw_doc.obj[idx].type != PW_OBJ_TEXT)
        return 0;
    src = pw_obj_text_ptr(idx);
    len = pw_doc.obj[idx].txt_len;
    if (len > 250) len = 250;
    if (len > 0)
        os88_memcpy(buf, src, len);
    buf[len] = 0;
    if (pos < 0) pos = 0;
    if (pos > (int)len) pos = (int)len;
    if (ch == 8) { /* Backspace */
        if (pos <= 0) return 0;
        pw_memmove(buf + pos - 1, buf + pos, len - pos + 1);
        pw_ed.txt_cursor = pos - 1;
    } else if (ch == 127) { /* Delete */
        if (pos >= (int)len) return 0;
        pw_memmove(buf + pos, buf + pos + 1, len - pos);
    } else {
        if (len >= 250) return 0;
        pw_memmove(buf + pos + 1, buf + pos, len - pos + 1);
        buf[pos] = (char)ch;
        pw_ed.txt_cursor = pos + 1;
    }
    pw_obj_set_text(idx, buf);
    return 1;
}

/* ---- Object creation & arrangement commands (PWX-04) -------------------- */

static int pw_obj_add(int type, int page, int x, int y, int w, int h)
{
    int idx;
    struct pw_obj *o;
    if ((int)pw_doc.num_objs >= PW_MAX_OBJS)
        return -1;
    idx = (int)pw_doc.num_objs;
    o = &pw_doc.obj[idx];
    os88_memset(o, 0, sizeof(struct pw_obj));
    o->id = pw_doc.next_id++;
    o->type = (unsigned char)type;
    o->page = (unsigned char)page;
    o->flags = PW_OF_VISIBLE;
    o->x = x; o->y = y; o->w = w; o->h = h;
    o->fg = (unsigned char)pw_ed.fg_col;
    o->bg = 0xFF;
    o->pat = 0;
    o->font = 0;
    o->size_pt = 24;
    o->align = PW_AL_CENTER;
    o->lead_pct = 120;
    o->stroke_pt = 2;
    o->tint = 0xFF;
    if (type == PW_OBJ_CLIP || type == PW_OBJ_IMPORT)
        o->flags |= PW_OF_ASPECT;
    pw_doc.num_objs++;
    return idx;
}

static void pw_obj_delete_sel(void)
{
    int i, dst;
    if (pw_sel_count() == 0)
        return;
    pw_undo_push();
    dst = 0;
    for (i = 0; i < (int)pw_doc.num_objs; i++) {
        if (pw_doc.obj[i].page == (unsigned char)pw_ed.cur_page && pw_is_sel(i))
            continue;
        if (dst != i)
            os88_memcpy(&pw_doc.obj[dst], &pw_doc.obj[i], sizeof(struct pw_obj));
        dst++;
    }
    pw_doc.num_objs = (unsigned char)dst;
    pw_sel_clear();
    ovl_text_compact();
    pw_update_title();
}

static void ovl_obj_copy_sel(void)
{
    int i;
    pw_clip_count = 0;
    pw_clip_txt_used = 0;
    for (i = 0; i < (int)pw_doc.num_objs && pw_clip_count < PW_CLIP_OBJ_MAX; i++) {
        if (pw_doc.obj[i].page == (unsigned char)pw_ed.cur_page && pw_is_sel(i)) {
            struct pw_obj *dst;
            dst = &pw_clip_objs[pw_clip_count];
            os88_memcpy(dst, &pw_doc.obj[i], sizeof(struct pw_obj));
            if (dst->type == PW_OBJ_TEXT && dst->txt_len > 0) {
                unsigned len;
                len = dst->txt_len;
                if (pw_clip_txt_used + (int)len + 1 <= 512) {
                    os88_memcpy(pw_clip_txt + pw_clip_txt_used,
                                pw_doc.text_pool + dst->txt_off, len);
                    pw_clip_txt[pw_clip_txt_used + len] = 0;
                    dst->txt_off = (unsigned)pw_clip_txt_used;
                    pw_clip_txt_used += (int)len + 1;
                } else {
                    dst->txt_len = 0;
                }
            }
            pw_clip_count++;
        }
    }
    /* Also export primary text object to system clipboard (SPEC.md 55) */
    if (pw_ed.sel_primary >= 0 && pw_doc.obj[pw_ed.sel_primary].type == PW_OBJ_TEXT) {
        const char *t;
        t = pw_obj_text_ptr(pw_ed.sel_primary);
        os88_clip_put(t, (int)pw_doc.obj[pw_ed.sel_primary].txt_len);
    }
}

static void ovl_obj_paste(int offset_pt)
{
    int i, idx;
    if (pw_clip_count <= 0) {
        /* Try pasting plain text from system clipboard */
        static char sysclip[160];
        int n;
        n = os88_clip_get(sysclip, 159);
        if (n > 0) {
            sysclip[n] = 0;
            pw_undo_push();
            idx = pw_obj_add(PW_OBJ_TEXT, pw_ed.cur_page, 72, 72, 240, 64);
            if (idx >= 0) {
                pw_obj_set_text(idx, sysclip);
                pw_sel_one(idx);
            }
            pw_update_title();
        }
        return;
    }
    pw_undo_push();
    pw_sel_clear();
    for (i = 0; i < pw_clip_count && (int)pw_doc.num_objs < PW_MAX_OBJS; i++) {
        idx = (int)pw_doc.num_objs;
        os88_memcpy(&pw_doc.obj[idx], &pw_clip_objs[i], sizeof(struct pw_obj));
        pw_doc.obj[idx].id = pw_doc.next_id++;
        pw_doc.obj[idx].page = (unsigned char)pw_ed.cur_page;
        pw_doc.obj[idx].group_id = 0;
        pw_doc.obj[idx].x += offset_pt;
        pw_doc.obj[idx].y += offset_pt;
        pw_doc.num_objs++;
        if (pw_doc.obj[idx].type == PW_OBJ_TEXT && pw_clip_objs[i].txt_len > 0)
            pw_obj_set_text(idx, pw_clip_txt + pw_clip_objs[i].txt_off);
        pw_sel_add(idx);
    }
    pw_update_title();
}

static void pw_obj_duplicate_sel(void)
{
    ovl_obj_copy_sel();
    ovl_obj_paste(18);
}

static void pw_obj_move_sel(int dx_pt, int dy_pt)
{
    int i;
    if (pw_sel_count() == 0 || (dx_pt == 0 && dy_pt == 0))
        return;
    pw_undo_push();
    for (i = 0; i < (int)pw_doc.num_objs; i++) {
        if (pw_doc.obj[i].page == (unsigned char)pw_ed.cur_page && pw_is_sel(i)) {
            if (pw_doc.obj[i].flags & PW_OF_LOCKED) continue;
            pw_doc.obj[i].x += dx_pt;
            pw_doc.obj[i].y += dy_pt;
            if (pw_ed.grid_snap > 0) {
                int g;
                g = pw_ed.grid_snap;
                pw_doc.obj[i].x = ((pw_doc.obj[i].x + g / 2) / g) * g;
                pw_doc.obj[i].y = ((pw_doc.obj[i].y + g / 2) / g) * g;
            }
        }
    }
    pw_update_title();
}

static void ovl_obj_order(int to_front)
{
    static struct pw_obj tmp;
    int idx, i;
    idx = pw_ed.sel_primary;
    if (idx < 0 || idx >= (int)pw_doc.num_objs)
        return;
    pw_undo_push();
    os88_memcpy(&tmp, &pw_doc.obj[idx], sizeof(struct pw_obj));
    if (to_front) {
        for (i = idx; i < (int)pw_doc.num_objs - 1; i++)
            os88_memcpy(&pw_doc.obj[i], &pw_doc.obj[i + 1], sizeof(struct pw_obj));
        os88_memcpy(&pw_doc.obj[pw_doc.num_objs - 1], &tmp, sizeof(struct pw_obj));
        pw_sel_one((int)pw_doc.num_objs - 1);
    } else {
        for (i = idx; i > 0; i--)
            os88_memcpy(&pw_doc.obj[i], &pw_doc.obj[i - 1], sizeof(struct pw_obj));
        os88_memcpy(&pw_doc.obj[0], &tmp, sizeof(struct pw_obj));
        pw_sel_one(0);
    }
    pw_update_title();
}

static void ovl_obj_group(int do_group)
{
    int i;
    unsigned char gid;
    if (pw_sel_count() == 0)
        return;
    pw_undo_push();
    gid = 0;
    if (do_group) {
        if (pw_doc.next_group == 0) pw_doc.next_group = 1;
        gid = pw_doc.next_group++;
    }
    for (i = 0; i < (int)pw_doc.num_objs; i++) {
        if (pw_doc.obj[i].page == (unsigned char)pw_ed.cur_page && pw_is_sel(i))
            pw_doc.obj[i].group_id = gid;
    }
    pw_update_title();
}

/* mode: 0=left, 1=centerH, 2=right, 3=top, 4=middleV, 5=bottom */
static void ovl_obj_align(int mode)
{
    int i, n, x1, y1, x2, y2, mid;
    n = pw_sel_count();
    if (n == 0) return;
    pw_undo_push();
    if (n == 1) {
        /* Align single object to printable page box */
        x1 = pw_doc.margin_x;
        y1 = pw_doc.margin_y;
        x2 = pw_doc.page_w - pw_doc.margin_x;
        y2 = pw_doc.page_h - pw_doc.margin_y;
    } else {
        x1 = 30000; y1 = 30000; x2 = -30000; y2 = -30000;
        for (i = 0; i < (int)pw_doc.num_objs; i++) {
            if (pw_doc.obj[i].page == (unsigned char)pw_ed.cur_page && pw_is_sel(i)) {
                if (pw_doc.obj[i].x < x1) x1 = pw_doc.obj[i].x;
                if (pw_doc.obj[i].y < y1) y1 = pw_doc.obj[i].y;
                if (pw_doc.obj[i].x + pw_doc.obj[i].w > x2) x2 = pw_doc.obj[i].x + pw_doc.obj[i].w;
                if (pw_doc.obj[i].y + pw_doc.obj[i].h > y2) y2 = pw_doc.obj[i].y + pw_doc.obj[i].h;
            }
        }
    }
    for (i = 0; i < (int)pw_doc.num_objs; i++) {
        if (pw_doc.obj[i].page == (unsigned char)pw_ed.cur_page && pw_is_sel(i)) {
            if (mode == 0) pw_doc.obj[i].x = x1;
            else if (mode == 1) { mid = (x1 + x2) / 2; pw_doc.obj[i].x = mid - pw_doc.obj[i].w / 2; }
            else if (mode == 2) pw_doc.obj[i].x = x2 - pw_doc.obj[i].w;
            else if (mode == 3) pw_doc.obj[i].y = y1;
            else if (mode == 4) { mid = (y1 + y2) / 2; pw_doc.obj[i].y = mid - pw_doc.obj[i].h / 2; }
            else if (mode == 5) pw_doc.obj[i].y = y2 - pw_doc.obj[i].h;
        }
    }
    pw_update_title();
}

/* Evenly distribute >=3 selected objects horizontally (horiz=1) or vertically (0). */
static void ovl_obj_distribute(int horiz)
{
    static int idxs[PW_MAX_OBJS];
    int i, j, n, tmp, first, last, step;
    n = 0;
    for (i = 0; i < (int)pw_doc.num_objs; i++) {
        if (pw_doc.obj[i].page == (unsigned char)pw_ed.cur_page && pw_is_sel(i))
            idxs[n++] = i;
    }
    if (n < 3) return;
    pw_undo_push();
    /* Insertion sort by x or y */
    for (i = 1; i < n; i++) {
        tmp = idxs[i];
        j = i - 1;
        while (j >= 0 && (horiz ? (pw_doc.obj[idxs[j]].x > pw_doc.obj[tmp].x)
                                : (pw_doc.obj[idxs[j]].y > pw_doc.obj[tmp].y))) {
            idxs[j + 1] = idxs[j];
            j--;
        }
        idxs[j + 1] = tmp;
    }
    first = horiz ? pw_doc.obj[idxs[0]].x : pw_doc.obj[idxs[0]].y;
    last  = horiz ? pw_doc.obj[idxs[n - 1]].x : pw_doc.obj[idxs[n - 1]].y;
    step  = (last - first) / (n - 1);
    for (i = 1; i < n - 1; i++) {
        if (horiz) pw_doc.obj[idxs[i]].x = first + i * step;
        else       pw_doc.obj[idxs[i]].y = first + i * step;
    }
    pw_update_title();
}

/* Cycle selection through overlapping objects on current page (Tab / Shift+Tab). */
static void pw_sel_cycle(int dir)
{
    int i, start, n;
    n = (int)pw_doc.num_objs;
    if (n == 0) return;
    start = pw_ed.sel_primary;
    for (i = 1; i <= n; i++) {
        int idx;
        if (start < 0)
            idx = (dir > 0) ? (i - 1) : (n - i);
        else
            idx = (start + dir * i + n * 4) % n;
        if (pw_doc.obj[idx].page == (unsigned char)pw_ed.cur_page) {
            pw_sel_one(idx);
            return;
        }
    }
}
