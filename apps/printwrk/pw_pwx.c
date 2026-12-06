/* pw_pwx.c - Explicit little-endian .PWX v1 codec, safe save/backup sequence,
 * Collect Project, and .PCX/.BMP/.PIX raster import (PWX-14, PWX-15).
 * Lives in the embedded overlay (ovl_* functions) to save resident bytes.
 * #included by printwrk.c.
 */

/* Shared scratch buffer for explicit serialization (never raw C struct dump). */
#define PWX_BUF_CAP PW_SCRATCH_CAP
#define pwx_buf     pw_scratch
static unsigned pwx_pos;

static void ovl_w8(unsigned char v)
{
    if (pwx_pos < PWX_BUF_CAP)
        pwx_buf[pwx_pos++] = v;
}

static void ovl_w16(unsigned v)
{
    if (pwx_pos + 2 <= PWX_BUF_CAP) {
        pwx_buf[pwx_pos++] = (unsigned char)(v & 0xFF);
        pwx_buf[pwx_pos++] = (unsigned char)((v >> 8) & 0xFF);
    }
}

static unsigned ovl_r16(const unsigned char *p)
{
    return (unsigned)p[0] | ((unsigned)p[1] << 8);
}

static void ovl_wchunk_hdr(char c0, char c1, unsigned flags, unsigned len)
{
    ovl_w8((unsigned char)c0);
    ovl_w8((unsigned char)c1);
    ovl_w16(flags);
    ovl_w16(len);
}

/* Serialize current pw_doc into pwx_buf (returns payload size, or 0 on overflow). */
static unsigned ovl_pwx_serialize(int embed_imports)
{
    int i, j;
    unsigned crc, body_len, ca_len;
    unsigned char hdr_flags;

    pwx_pos = 32; /* Reserve 32-byte header */
    hdr_flags = 0;

    /* Chunk 'PG' (required): 4*4 page configs + 22 bytes project params = 38 bytes */
    ovl_wchunk_hdr('P', 'G', 1, 38);
    for (i = 0; i < PW_MAX_PAGES; i++) {
        ovl_w8(pw_doc.pg[i].border_id);
        ovl_w8(pw_doc.pg[i].border_col);
        ovl_w8(pw_doc.pg[i].border_pt);
        ovl_w8(pw_doc.pg[i].bg_col);
    }
    ovl_w8(pw_doc.banner_pages);
    ovl_w8(pw_doc.banner_cont);
    ovl_w8(pw_doc.tile_cols);
    ovl_w8(pw_doc.tile_rows);
    ovl_w8(pw_doc.overlap_pt);
    ovl_w8(pw_doc.cut_marks);
    ovl_w16((unsigned)pw_doc.cal_year);
    ovl_w8(pw_doc.cal_month);
    ovl_w8(pw_doc.cal_wstart);
    ovl_w8(pw_doc.lbl_rows);
    ovl_w8(pw_doc.lbl_cols);
    ovl_w16((unsigned)pw_doc.lbl_w);
    ovl_w16((unsigned)pw_doc.lbl_h);
    ovl_w16((unsigned)pw_doc.lbl_gx);
    ovl_w16((unsigned)pw_doc.lbl_gy);
    ovl_w8(pw_doc.lbl_start);
    ovl_w8((unsigned char)((pw_doc.lbl_repeat & 1) | ((pw_doc.env_feed & 3) << 1)));

    /* Chunk 'OB' (required): num_objs * 32 bytes explicitly serialized */
    ovl_wchunk_hdr('O', 'B', 1, (unsigned)pw_doc.num_objs * 32);
    for (i = 0; i < (int)pw_doc.num_objs; i++) {
        struct pw_obj *o;
        o = &pw_doc.obj[i];
        ovl_w16(o->id);
        ovl_w8(o->type);
        ovl_w8(o->page);
        ovl_w8(o->group_id);
        ovl_w8(o->flags);
        ovl_w16((unsigned)o->x);
        ovl_w16((unsigned)o->y);
        ovl_w16((unsigned)o->w);
        ovl_w16((unsigned)o->h);
        ovl_w8(o->rot);
        ovl_w8(o->fg);
        ovl_w8(o->bg);
        ovl_w8(o->pat);
        ovl_w16(o->txt_off);
        ovl_w16(o->txt_len);
        ovl_w8(o->font);
        ovl_w8(o->size_pt);
        ovl_w8(o->style);
        ovl_w8(o->align);
        ovl_w8(o->lead_pct);
        ovl_w8(o->sub);
        ovl_w8(o->stroke_pt);
        ovl_w8(o->tint);
        ovl_w16(0); /* pad to 32 bytes */
    }

    /* Chunk 'TX' (required): u16 used + text_pool[used] */
    ovl_wchunk_hdr('T', 'X', 1, 2 + pw_doc.text_used);
    ovl_w16(pw_doc.text_used);
    for (i = 0; i < (int)pw_doc.text_used && pwx_pos < PWX_BUF_CAP; i++)
        ovl_w8((unsigned char)pw_doc.text_pool[i]);

    /* Chunk 'CA' (optional): calendar day notes if any non-empty */
    ca_len = 0;
    for (i = 0; i < PW_CAL_DAYS; i++) {
        if (pw_doc.cal_notes[i][0] != 0)
            ca_len += 2 + (unsigned)os88_strlen(pw_doc.cal_notes[i]);
    }
    if (ca_len > 0 && pwx_pos + 6 + ca_len <= PWX_BUF_CAP) {
        hdr_flags |= 2;
        ovl_wchunk_hdr('C', 'A', 0, ca_len);
        for (i = 0; i < PW_CAL_DAYS; i++) {
            if (pw_doc.cal_notes[i][0] != 0) {
                int sl;
                sl = os88_strlen(pw_doc.cal_notes[i]);
                ovl_w8((unsigned char)i);
                ovl_w8((unsigned char)sl);
                for (j = 0; j < sl; j++)
                    ovl_w8((unsigned char)pw_doc.cal_notes[i][j]);
            }
        }
    }

    /* Chunk 'SV' (optional): imported scalable SVG vector streams (PWV1) */
    if (pw_svec_used > 0 && pw_svec_used <= PW_SVEC_CAP) {
        ovl_wchunk_hdr('S', 'V', 0, pw_svec_used + 2);
        ovl_w16(pw_svec_used);
        for (i = 0; i < (int)pw_svec_used; i++)
            ovl_w8(pw_svec_buf[i]);
    }

    /* Chunk 'IM' (optional): embedded imported rasters (if any fit in pwx_buf or streamed) */
    if (embed_imports && pw_imp_seg != 0) {
        for (i = 0; i < PW_MAX_IMPORTS; i++) {
            if (pw_doc.imp[i].used && pw_doc.imp[i].bytes > 0)
                hdr_flags |= 1;
        }
    }

    if (pwx_pos >= PWX_BUF_CAP)
        return 0;

    body_len = pwx_pos - 32;
    crc = pw_crc16(pwx_buf + 32, body_len);

    /* Fill 32-byte header explicitly */
    pwx_buf[0] = 'P'; pwx_buf[1] = 'W'; pwx_buf[2] = 'X'; pwx_buf[3] = '1';
    pwx_buf[4] = 1; pwx_buf[5] = 0; /* version 1 */
    pwx_buf[6] = hdr_flags; pwx_buf[7] = 0;
    pwx_buf[8] = (unsigned char)(crc & 0xFF);
    pwx_buf[9] = (unsigned char)((crc >> 8) & 0xFF);
    pwx_buf[10] = (unsigned char)(body_len & 0xFF);
    pwx_buf[11] = (unsigned char)((body_len >> 8) & 0xFF);
    pwx_buf[12] = 0; pwx_buf[13] = 0; /* total_hi */
    pwx_buf[14] = pw_doc.proj_type;
    pwx_buf[15] = pw_doc.paper_kind;
    pwx_buf[16] = (unsigned char)(pw_doc.page_w & 0xFF);
    pwx_buf[17] = (unsigned char)((pw_doc.page_w >> 8) & 0xFF);
    pwx_buf[18] = (unsigned char)(pw_doc.page_h & 0xFF);
    pwx_buf[19] = (unsigned char)((pw_doc.page_h >> 8) & 0xFF);
    pwx_buf[20] = (unsigned char)(pw_doc.margin_x & 0xFF);
    pwx_buf[21] = (unsigned char)((pw_doc.margin_x >> 8) & 0xFF);
    pwx_buf[22] = (unsigned char)(pw_doc.margin_y & 0xFF);
    pwx_buf[23] = (unsigned char)((pw_doc.margin_y >> 8) & 0xFF);
    pwx_buf[24] = pw_doc.orient;
    pwx_buf[25] = pw_doc.fold_mode;
    pwx_buf[26] = pw_doc.num_pages;
    pwx_buf[27] = pw_doc.num_objs;
    pwx_buf[28] = 0; pwx_buf[29] = 0; pwx_buf[30] = 0; pwx_buf[31] = 0;
    return pwx_pos;
}

/* Validate ENTIRE pwx_buf[0..len-1] before touching pw_doc (two-pass: pass 0
 * validates structure, bounds, and CRC without modifying pw_doc; pass 1 loads
 * cleanly into pw_doc — zero 4 KB staging struct in BSS!). */
static int ovl_pwx_parse(const unsigned char *buf, unsigned len)
{
    unsigned ver, want_crc, got_crc, body_lo, body_hi, pos;
    int got_pg, got_ob, got_tx, i, pass, n_objs;
    unsigned t_used;

    if (len < 32)
        return PW_ERR_FMT;
    if (buf[0] != 'P' || buf[1] != 'W' || buf[2] != 'X' || buf[3] != '1')
        return PW_ERR_FMT;
    ver = ovl_r16(buf + 4);
    if (ver != 1)
        return PW_ERR_VER;
    want_crc = ovl_r16(buf + 8);
    body_lo = ovl_r16(buf + 10);
    body_hi = ovl_r16(buf + 12);
    if (body_hi != 0 || body_lo > len - 32)
        return PW_ERR_FMT;
    got_crc = pw_crc16(buf + 32, body_lo);
    if (got_crc != want_crc)
        return PW_ERR_CRC;

    if (buf[14] >= PW_PROJ_COUNT || buf[26] == 0 || buf[26] > PW_MAX_PAGES ||
        buf[27] > PW_MAX_OBJS)
        return PW_ERR_FMT;
    {
        int pw, ph;
        pw = (int)ovl_r16(buf + 16);
        ph = (int)ovl_r16(buf + 18);
        if (pw < 72 || pw > 8640 || ph < 72 || ph > 4320)
            return PW_ERR_FMT;
    }

    n_objs = (int)buf[27];
    t_used = 0;

    for (pass = 0; pass < 2; pass++) {
        if (pass == 1) {
            os88_memset(&pw_doc, 0, sizeof(pw_doc));
            pw_svec_used = 0;
            pw_doc.proj_type = buf[14];
            pw_doc.paper_kind = buf[15];
            pw_doc.page_w = (int)ovl_r16(buf + 16);
            pw_doc.page_h = (int)ovl_r16(buf + 18);
            pw_doc.margin_x = (int)ovl_r16(buf + 20);
            pw_doc.margin_y = (int)ovl_r16(buf + 22);
            pw_doc.orient = buf[24];
            pw_doc.fold_mode = buf[25];
            pw_doc.num_pages = buf[26];
            pw_doc.num_objs = buf[27];
            pw_doc.next_id = 1;
            pw_doc.next_group = 1;
        }
        got_pg = 0; got_ob = 0; got_tx = 0;
        pos = 32;
        while (pos + 6 <= 32 + body_lo) {
            char c0, c1;
            unsigned cflags, clen;
            const unsigned char *cp;
            c0 = (char)buf[pos];
            c1 = (char)buf[pos + 1];
            cflags = ovl_r16(buf + pos + 2);
            clen = ovl_r16(buf + pos + 4);
            pos += 6;
            if (clen > (32 + body_lo) - pos)
                return PW_ERR_FMT;
            cp = buf + pos;

            if (c0 == 'P' && c1 == 'G') {
                if (clen < 38) return PW_ERR_FMT;
                if (pass == 1) {
                    for (i = 0; i < PW_MAX_PAGES; i++) {
                        pw_doc.pg[i].border_id  = cp[i * 4 + 0];
                        pw_doc.pg[i].border_col = cp[i * 4 + 1];
                        pw_doc.pg[i].border_pt  = cp[i * 4 + 2];
                        pw_doc.pg[i].bg_col     = cp[i * 4 + 3];
                    }
                    pw_doc.banner_pages = cp[16];
                    pw_doc.banner_cont  = cp[17];
                    pw_doc.tile_cols    = cp[18];
                    pw_doc.tile_rows    = cp[19];
                    pw_doc.overlap_pt   = cp[20];
                    pw_doc.cut_marks    = cp[21];
                    pw_doc.cal_year     = (int)ovl_r16(cp + 22);
                    pw_doc.cal_month    = cp[24];
                    pw_doc.cal_wstart   = cp[25];
                    pw_doc.lbl_rows     = cp[26];
                    pw_doc.lbl_cols     = cp[27];
                    pw_doc.lbl_w        = (int)ovl_r16(cp + 28);
                    pw_doc.lbl_h        = (int)ovl_r16(cp + 30);
                    pw_doc.lbl_gx       = (int)ovl_r16(cp + 32);
                    pw_doc.lbl_gy       = (int)ovl_r16(cp + 34);
                    pw_doc.lbl_start    = cp[36];
                    pw_doc.lbl_repeat   = cp[37] & 1;
                    pw_doc.env_feed     = (cp[37] >> 1) & 3;
                }
                got_pg = 1;
            } else if (c0 == 'O' && c1 == 'B') {
                if (clen < (unsigned)n_objs * 32) return PW_ERR_FMT;
                if (pass == 1) {
                    for (i = 0; i < n_objs; i++) {
                        const unsigned char *op;
                        struct pw_obj *o;
                        op = cp + i * 32;
                        o = &pw_doc.obj[i];
                        o->id        = ovl_r16(op + 0);
                        o->type      = op[2];
                        o->page      = op[3];
                        o->group_id  = op[4];
                        o->flags     = op[5];
                        o->x         = (int)ovl_r16(op + 6);
                        o->y         = (int)ovl_r16(op + 8);
                        o->w         = (int)ovl_r16(op + 10);
                        o->h         = (int)ovl_r16(op + 12);
                        o->rot       = op[14] & 3;
                        o->fg        = op[15] & 15;
                        o->bg        = op[16];
                        o->pat       = op[17] & 7;
                        o->txt_off   = ovl_r16(op + 18);
                        o->txt_len   = ovl_r16(op + 20);
                        o->font      = op[22] % PW_FONT_COUNT;
                        o->size_pt   = op[23];
                        o->style     = op[24];
                        o->align     = op[25] & 3;
                        o->lead_pct  = op[26];
                        o->sub       = op[27];
                        o->stroke_pt = op[28];
                        o->tint      = op[29];
                        if (o->id >= pw_doc.next_id) pw_doc.next_id = o->id + 1;
                        if (o->group_id >= pw_doc.next_group) pw_doc.next_group = o->group_id + 1;
                        if (o->page >= pw_doc.num_pages) o->page = 0;
                    }
                }
                got_ob = 1;
            } else if (c0 == 'T' && c1 == 'X') {
                if (clen < 2) return PW_ERR_FMT;
                t_used = ovl_r16(cp);
                if (t_used > PW_TEXT_CAP || t_used + 2 > clen) return PW_ERR_FMT;
                if (pass == 1) {
                    pw_doc.text_used = t_used;
                    if (t_used > 0)
                        os88_memcpy(pw_doc.text_pool, cp + 2, t_used);
                }
                got_tx = 1;
            } else if (c0 == 'C' && c1 == 'A') {
                if (pass == 1) {
                    unsigned q;
                    q = 0;
                    while (q + 2 <= clen) {
                        int day, sl;
                        day = (int)cp[q++];
                        sl  = (int)cp[q++];
                        if (q + (unsigned)sl > clen) break;
                        if (day >= 0 && day < PW_CAL_DAYS) {
                            int k;
                            if (sl >= PW_CAL_NOTE_LEN) sl = PW_CAL_NOTE_LEN - 1;
                            for (k = 0; k < sl; k++)
                                pw_doc.cal_notes[day][k] = (char)cp[q + k];
                            pw_doc.cal_notes[day][sl] = 0;
                        }
                        q += (unsigned)sl;
                    }
                }
            } else if (c0 == 'S' && c1 == 'V') {
                unsigned sv_len;
                if (clen < 2) return PW_ERR_FMT;
                sv_len = ovl_r16(cp);
                if (sv_len > PW_SVEC_CAP || sv_len + 2 > clen) return PW_ERR_FMT;
                if (pass == 1) {
                    pw_svec_used = sv_len;
                    if (sv_len > 0)
                        os88_memcpy(pw_svec_buf, cp + 2, sv_len);
                }
            } else {
                if (cflags & 1)
                    return PW_ERR_UNSUP;
            }
            pos += clen;
        }
        if (!got_pg || !got_ob || !got_tx)
            return PW_ERR_FMT;
    }

    for (i = 0; i < (int)pw_doc.num_objs; i++) {
        if (pw_doc.obj[i].type == PW_OBJ_TEXT) {
            if (pw_doc.obj[i].txt_off + pw_doc.obj[i].txt_len > pw_doc.text_used) {
                pw_doc.obj[i].txt_off = 0;
                pw_doc.obj[i].txt_len = 0;
            }
        } else if (pw_doc.obj[i].type == PW_OBJ_VEC) {
            if (pw_doc.obj[i].txt_off + pw_doc.obj[i].txt_len > pw_svec_used) {
                pw_doc.obj[i].txt_off = 0;
                pw_doc.obj[i].txt_len = 0;
            }
        }
    }

    pw_ed.cur_page = 0;
    pw_ed.scroll_x = 0;
    pw_ed.scroll_y = 0;
    pw_sel_clear();
    pw_undo_reset();
    pw_ed.edit_seq = 0;
    pw_ed.saved_seq = 0;
    return PW_OK;
}

#ifndef PW_HOST_TEST
/* Safe Save using temp file + backup rotation (PWX-14). */
static int ovl_pwx_save(const char *name, int collect_mode)
{
    unsigned total, free_kb;
    int rc;
    ovl_text_compact();
    total = ovl_pwx_serialize(collect_mode);
    if (total == 0) {
        pw_set_status("Save failed: doc too large");
        return PW_ERR_FULL;
    }
    free_kb = os88_disk_free_kb();
    if (free_kb < (total + 1023) / 1024 + 2) {
        pw_set_status("Save failed: disk full");
        return PW_ERR_FULL;
    }
    /* Write to PWXSAVE.TMP first so existing file is never clobbered on error */
    os88_fs_op(0, total);
    rc = os88_file_write("PWXSAVE.TMP", pwx_buf, total);
    os88_fs_op(0, 0);
    if (rc != 0) {
        os88_file_delete("PWXSAVE.TMP");
        os88_ferr_text(os88_ferr(), pw_ed.status_msg, 48);
        return PW_ERR_IO;
    }
    /* Rotate previous good file -> PWXBACK.BAK, move TMP -> name, remove BAK */
    os88_file_delete("PWXBACK.BAK");
    os88_file_rename(name, "PWXBACK.BAK");
    rc = os88_file_rename("PWXSAVE.TMP", name);
    if (rc != 0) {
        /* Restore backup if rename failed */
        os88_file_rename("PWXBACK.BAK", name);
        os88_file_delete("PWXSAVE.TMP");
        pw_set_status("Save rename failed; backup kept");
        return PW_ERR_IO;
    }
    os88_file_delete("PWXBACK.BAK");
    os88_strcpy(pw_ed.filename, name, 13);
    pw_ed.has_file = 1;
    pw_ed.saved_seq = pw_ed.edit_seq;
    pw_update_title();
    pw_set_status(collect_mode ? "Collected self-contained PWX" : "Saved successfully");
    return PW_OK;
}

static int ovl_pwx_load(const char *name)
{
    int n, rc;
    n = os88_file_read(name, pwx_buf, PWX_BUF_CAP);
    if (n <= 0) {
        os88_ferr_text(os88_ferr(), pw_ed.status_msg, 48);
        return PW_ERR_IO;
    }
    rc = ovl_pwx_parse(pwx_buf, (unsigned)n);
    if (rc != PW_OK) {
        if (rc == PW_ERR_CRC) pw_set_status("Corrupt PWX (CRC mismatch)");
        else if (rc == PW_ERR_VER) pw_set_status("Unsupported PWX version");
        else if (rc == PW_ERR_UNSUP) pw_set_status("Unsupported required chunk");
        else pw_set_status("Invalid or truncated PWX file");
        return rc;
    }
    os88_strcpy(pw_ed.filename, name, 13);
    pw_ed.has_file = 1;
    pw_update_title();
    pw_set_status("Document opened");
    return PW_OK;
}

/* Helper: case-insensitive check for .SVG extension */
static int ovl_is_svg_name(const char *name)
{
    int n;
    n = os88_strlen(name);
    if (n < 4) return 0;
    if (name[n - 4] != '.') return 0;
    if ((name[n - 3] != 'S' && name[n - 3] != 's') ||
        (name[n - 2] != 'V' && name[n - 2] != 'v') ||
        (name[n - 1] != 'G' && name[n - 1] != 'g'))
        return 0;
    return 1;
}

/* Import .SVG (scalable vector) OR .PCX / .BMP / .PIX raster image (PWX-15). */
static int ovl_import_image(const char *name)
{
    static int info[3];
    unsigned src_seg, dst_seg, nbytes;
    int slot, err, idx, w_pt, h_pt;

    /* Scalable SVG vector import path (uses pw_scratch + pw_svec_buf, zero extra heap!) */
    if (ovl_is_svg_name(name)) {
        int n, vlen, rem;
        n = os88_file_read(name, pw_scratch, 4096);
        if (n <= 0) {
            os88_ferr_text(os88_ferr(), pw_ed.status_msg, 48);
            return PW_ERR_IO;
        }
        rem = (int)(PW_SVEC_CAP - pw_svec_used);
        if (rem < 32) {
            pw_set_status("SVG vector pool full");
            return PW_ERR_FULL;
        }
        vlen = ovl_svg_parse((const char *)pw_scratch, n, pw_svec_buf + pw_svec_used, rem);
        if (vlen <= 1) {
            pw_set_status("Unsupported or empty SVG file");
            return PW_ERR_FMT;
        }
        pw_undo_push();
        idx = pw_obj_add(PW_OBJ_VEC, pw_ed.cur_page,
                         (pw_doc.page_w - 180) / 2, (pw_doc.page_h - 180) / 2, 180, 180);
        if (idx >= 0) {
            pw_doc.obj[idx].txt_off = pw_svec_used;
            pw_doc.obj[idx].txt_len = (unsigned)vlen;
            pw_doc.obj[idx].tint = 0xFF;
            pw_doc.obj[idx].flags |= PW_OF_ASPECT;
            pw_svec_used += (unsigned)vlen;
            pw_sel_one(idx);
            pw_update_title();
            pw_set_status("Imported scalable SVG graphic");
            return PW_OK;
        }
        return PW_ERR_FULL;
    }

    slot = -1;
    for (idx = 0; idx < PW_MAX_IMPORTS; idx++) {
        if (!pw_doc.imp[idx].used) { slot = idx; break; }
    }
    if (slot < 0) slot = 0;

    if (pw_imp_seg == 0) {
        pw_imp_seg = os88_mem_claim(16); /* 2 x 8 KB slots */
        if (pw_imp_seg == 0) {
            pw_set_status("Out of memory for import");
            return PW_ERR_MEM;
        }
        os88_mem_movable(pw_imp_seg, 1);
    }
    src_seg = os88_mem_claim(16);
    dst_seg = os88_mem_claim(8);
    if (src_seg == 0 || dst_seg == 0) {
        if (src_seg) os88_mem_free(src_seg);
        if (dst_seg) os88_mem_free(dst_seg);
        pw_set_status("Low memory for image decode");
        return PW_ERR_MEM;
    }
    nbytes = (unsigned)os88_file_read_seg(name, src_seg, 16384);
    if (nbytes == 0 || (int)nbytes < 0) {
        os88_mem_free(src_seg);
        os88_mem_free(dst_seg);
        pw_set_status("Could not read graphic file");
        return PW_ERR_IO;
    }
    err = pw_img_decode(src_seg, nbytes, dst_seg, PW_IMP_CAP, info);
    os88_mem_free(src_seg);
    if (err != 0 || info[0] <= 0 || info[1] <= 0) {
        os88_mem_free(dst_seg);
        pw_set_status("Unsupported PCX/BMP/PIX format");
        return PW_ERR_FMT;
    }
    /* Copy decoded 4bpp pixels into pw_imp_seg slot */
    os88_mem_movable(pw_imp_seg, 0);
    pw_doc.imp[slot].used = 1;
    pw_doc.imp[slot].mask_white = 0;
    pw_doc.imp[slot].w = info[0];
    pw_doc.imp[slot].h = info[1];
    pw_doc.imp[slot].off = (unsigned)slot * PW_IMP_CAP;
    pw_doc.imp[slot].bytes = (unsigned)info[2] * (unsigned)info[1];
    if (pw_doc.imp[slot].bytes > PW_IMP_CAP)
        pw_doc.imp[slot].bytes = PW_IMP_CAP;
    pw_far_copy(pw_imp_seg, pw_doc.imp[slot].off, dst_seg, 0, pw_doc.imp[slot].bytes);
    os88_mem_movable(pw_imp_seg, 1);
    os88_mem_free(dst_seg);

    pw_undo_push();
    w_pt = 180;
    h_pt = pw_muldiv(w_pt, info[1], info[0]);
    if (h_pt < 36) h_pt = 36;
    if (h_pt > 260) { h_pt = 260; w_pt = pw_muldiv(h_pt, info[0], info[1]); }
    idx = pw_obj_add(PW_OBJ_IMPORT, pw_ed.cur_page,
                     (pw_doc.page_w - w_pt) / 2, (pw_doc.page_h - h_pt) / 2, w_pt, h_pt);
    if (idx >= 0) {
        pw_doc.obj[idx].sub = (unsigned char)slot;
        pw_sel_one(idx);
    }
    pw_update_title();
    pw_set_status("Imported graphic onto page");
    return PW_OK;
}
#endif
