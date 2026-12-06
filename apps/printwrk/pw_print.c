/* pw_print.c - Banded 1bpp Epson ESC/P dot-matrix printer spooler (60/120 DPI
 * + Draft), hardware LPT1..LPT3 transport, and streaming portable PBM (P4)
 * exporter (PWX-08, PWX-09, PWX-11, PWX-16, PWX-17).
 * Uses the EXACT SAME pw_render_sheet() engine as screen and Print Preview!
 * Lives in the overlay (ovl_*).
 * #included by printwrk.c.
 */

/* Band parameters (fits in a single 4 KB temporary claim!):
 *   Standard/Draft (60 DPI): Letter 8" printable = 480 px wide, stride = 60 B.
 *     4096 / 60 = 64 rows per band (8 ESC/P 8-pin passes per band!).
 *   High Quality (120 DPI): 8" printable = 960 px wide, stride = 120 B.
 *     4096 / 120 = 32 rows per band (4 ESC/P 8-pin passes per band!).
 */
#define PW_PBAND_KB    4
#define PW_PBAND_BYTES 4096

#define prn_outbuf  (pw_scratch)
#define prn_colbuf  (pw_scratch + 2048)
#define prn_rowbuf  (pw_scratch + 3072)
static unsigned prn_out_len;
static unsigned prn_clus_sz;
static unsigned prn_wseq_tok;
static unsigned prn_io_seg;
static unsigned prn_lpt_port;
static int      prn_is_lpt;
static int      prn_cancel_flag;

/* Flush prn_outbuf to either sequential file stream or LPT port. */
static int ovl_prn_flush(int is_last)
{
    int rc;
#ifndef PW_HOST_TEST
    if (os88_key_down(0x01)) { /* ESC pressed -> live cancel */
        prn_cancel_flag = 1;
        return PW_ERR_CANCEL;
    }
    if (prn_is_lpt) {
        if (prn_out_len > 0) {
            rc = pw_lpt_send(prn_lpt_port, prn_outbuf, prn_out_len, 72);
            prn_out_len = 0;
            if (rc != 0) {
                if (rc == -4) { prn_cancel_flag = 1; return PW_ERR_CANCEL; }
                return PW_ERR_IO;
            }
        }
        return PW_OK;
    }
    if (prn_out_len > 0 || is_last) {
        if (prn_out_len > 0 && prn_io_seg != 0) {
            os88_seg_put(prn_io_seg, 0, prn_outbuf, prn_out_len);
            rc = os88_file_write_seq(pw_prn.out_name, prn_io_seg, 0,
                                     prn_out_len, 1 /* WSEQF_HELD */, &prn_wseq_tok);
            prn_out_len = 0;
            if (rc != 0) return PW_ERR_IO;
        }
        if (is_last && prn_wseq_tok != 0 && prn_io_seg != 0) {
            /* Commit held stream with CX=0 (SPEC.md 18.4.9) */
            os88_file_write_seq(pw_prn.out_name, prn_io_seg, 0, 0, 1, &prn_wseq_tok);
            prn_wseq_tok = 0;
        }
    }
#else
    /* Host test hook implemented in hosttest harness */
    if (prn_out_len > 0) {
        pw_host_prn_sink(prn_outbuf, prn_out_len);
        prn_out_len = 0;
    }
    (void)is_last;
    (void)rc;
#endif
    return PW_OK;
}

static int ovl_prn_emit(const unsigned char *data, unsigned n)
{
    unsigned i;
    for (i = 0; i < n; i++) {
        prn_outbuf[prn_out_len++] = data[i];
        if (prn_out_len >= prn_clus_sz) {
            int rc;
            rc = ovl_prn_flush(0);
            if (rc != PW_OK) return rc;
        }
    }
    return PW_OK;
}

static int ovl_prn_byte(unsigned char b)
{
    prn_outbuf[prn_out_len++] = b;
    if (prn_out_len >= prn_clus_sz)
        return ovl_prn_flush(0);
    return PW_OK;
}

static int ovl_prn_str(const char *s)
{
    int rc;
    while (*s) {
        rc = ovl_prn_byte((unsigned char)*s++);
        if (rc != PW_OK) return rc;
    }
    return PW_OK;
}

/* Compute exact dot dimensions (w_px, h_px) for one physical sheet at chosen quality. */
static void ovl_prn_sheet_dots(int *dw, int *dh)
{
    static int sw, sh;
    int dpi_x, dpi_y;
    pw_sheet_size_pt(&sw, &sh);
    if (pw_doc.proj_type == PW_PROJ_CARD && pw_doc.fold_mode == PW_FOLD_HALF && sw < sh) {
        int t; t = sw; sw = sh; sh = t;
    }
    /* Epson ESC/P 9-pin: vertical density is 72 DPI (8 pins = 8/72" = 24/216");
     * horizontal density is 60 DPI (ESC K, std/draft) or 120 DPI (ESC L, high). */
    dpi_y = 72;
    dpi_x = (pw_prn.quality == PW_QUAL_HIGH) ? 120 : 60;
    *dw = pw_muldiv(sw, dpi_x, 72);
    *dh = pw_muldiv(sh, dpi_y, 72);
    /* Clamp to safe 4 KB band width (max 960 px) and multiple of 8 */
    if (*dw > 960) *dw = 960;
    *dw = (*dw + 7) & ~7;
    if (*dw < 64) *dw = 64;
    if (*dh < 64) *dh = 64;
}

/* Emit one sheet as Epson ESC/P monochrome 8-pin graphics using banded 1bpp render. */
static int ovl_prn_sheet_escp(unsigned pseg, int sheet_idx, int dw, int dh, int emit_ff)
{
    unsigned char *col_buf;
    unsigned stride;
    int band_h, y, r, rc;
    unsigned char cmd;
    col_buf = prn_colbuf;

    stride = (unsigned)(dw >> 3);
    band_h = (int)(PW_PBAND_BYTES / stride);
    band_h = band_h & ~7; /* exact multiple of 8 vertical pins */
    if (band_h < 8) band_h = 8;
    if (band_h > 64) band_h = 64;

    /* ESC 3 24 : set line spacing to 24/216" = 8/72" (exact 8-pin graphics advance) */
    if ((rc = ovl_prn_byte(0x1B)) != PW_OK) return rc;
    if ((rc = ovl_prn_byte('3'))  != PW_OK) return rc;
    if ((rc = ovl_prn_byte(24))   != PW_OK) return rc;

    cmd = (pw_prn.quality == PW_QUAL_HIGH) ? 'L' : 'K';

    for (y = 0; y < dh; y += band_h) {
        int bh;
        bh = dh - y;
        if (bh > band_h) bh = band_h;
        pw_far_zero(pseg, 0, stride * (unsigned)bh);
        pw_pband_set(pseg, stride, dw, y, bh);
        ovl_render_sheet(sheet_idx, 0, 0, dw, dh, 1 /* mono */, 1 /* is_printer */);
        pw_pband_off();

        for (r = 0; r < bh; r += 8) {
            int rem, trim_w;
            rem = bh - r;
            if (rem > 8) rem = 8;
            pw_pband_escp(pseg, stride, dw, r, rem, col_buf);
            /* Draft mode: thin odd columns for faster dot-matrix pass while keeping all graphics */
            if (pw_prn.quality == PW_QUAL_DRAFT) {
                int x;
                for (x = 1; x < dw; x += 2)
                    col_buf[x] &= 0xAA;
            }
            /* Trim trailing blank columns to save bytes & printhead travel */
            trim_w = dw;
            while (trim_w > 0 && col_buf[trim_w - 1] == 0)
                trim_w--;
            if (trim_w > 0) {
                if ((rc = ovl_prn_byte(0x1B)) != PW_OK) return rc;
                if ((rc = ovl_prn_byte(cmd))  != PW_OK) return rc;
                if ((rc = ovl_prn_byte((unsigned char)(trim_w & 0xFF))) != PW_OK) return rc;
                if ((rc = ovl_prn_byte((unsigned char)((trim_w >> 8) & 0xFF))) != PW_OK) return rc;
                if ((rc = ovl_prn_emit(col_buf, (unsigned)trim_w)) != PW_OK) return rc;
            }
            /* CR LF advances 8 vertical pins */
            if ((rc = ovl_prn_byte(0x0D)) != PW_OK) return rc;
            if ((rc = ovl_prn_byte(0x0A)) != PW_OK) return rc;
        }
#ifndef PW_HOST_TEST
        os88_task_yield();
        if (os88_key_down(0x01)) {
            prn_cancel_flag = 1;
            return PW_ERR_CANCEL;
        }
#endif
    }

    if (emit_ff) {
        if ((rc = ovl_prn_byte(0x0C)) != PW_OK) return rc; /* Form Feed */
    }
    return PW_OK;
}

/* Emit one sheet as portable binary monochrome PBM ('P4\nW H\n' + row-major MSB bits). */
static int ovl_prn_sheet_pbm(unsigned pseg, int sheet_idx, int dw, int dh)
{
    static char hdr[32];
    static char num[8];
    unsigned char *row_buf;
    unsigned stride;
    int band_h, y, r, rc;
    row_buf = prn_rowbuf;

    stride = (unsigned)(dw >> 3);
    band_h = (int)(PW_PBAND_BYTES / stride);
    if (band_h < 8) band_h = 8;
    if (band_h > 64) band_h = 64;

    /* Build P4 header */
    os88_strcpy(hdr, "P4\n", 32);
    os88_utoa((unsigned)dw, num);
    os88_strcpy(hdr + os88_strlen(hdr), num, 32 - os88_strlen(hdr));
    os88_strcpy(hdr + os88_strlen(hdr), " ", 32 - os88_strlen(hdr));
    os88_utoa((unsigned)dh, num);
    os88_strcpy(hdr + os88_strlen(hdr), num, 32 - os88_strlen(hdr));
    os88_strcpy(hdr + os88_strlen(hdr), "\n", 32 - os88_strlen(hdr));
    if ((rc = ovl_prn_str(hdr)) != PW_OK) return rc;

    for (y = 0; y < dh; y += band_h) {
        int bh;
        bh = dh - y;
        if (bh > band_h) bh = band_h;
        pw_far_zero(pseg, 0, stride * (unsigned)bh);
        pw_pband_set(pseg, stride, dw, y, bh);
        ovl_render_sheet(sheet_idx, 0, 0, dw, dh, 1, 1);
        pw_pband_off();

        for (r = 0; r < bh; r++) {
            os88_seg_get(row_buf, pseg, (unsigned)r * stride, stride);
            if ((rc = ovl_prn_emit(row_buf, stride)) != PW_OK) return rc;
        }
#ifndef PW_HOST_TEST
        os88_task_yield();
        if (os88_key_down(0x01)) {
            prn_cancel_flag = 1;
            return PW_ERR_CANCEL;
        }
#endif
    }
    return PW_OK;
}

/* Main print / export job runner with bounded 4 KB claim, progress, and cancel. */
static int ovl_print_run(void)
{
    static int dw, dh;
    unsigned pseg;
    int total_sh, pfrom, pto, copies, c, s, rc;

    prn_cancel_flag = 0;
    prn_out_len = 0;
    prn_wseq_tok = 0;
    prn_is_lpt = 0;
    prn_lpt_port = 0;

    total_sh = pw_total_sheets();
    pfrom = pw_prn.page_from;
    pto   = pw_prn.page_to;
    if (pfrom < 1) pfrom = 1;
    if (pto < pfrom || pto > total_sh) pto = total_sh;
    copies = pw_prn.copies;
    if (copies < 1) copies = 1;
    if (copies > 9) copies = 9;

    if (pw_prn.dest >= PW_PRN_LPT1 && pw_prn.dest <= PW_PRN_LPT3) {
#ifndef PW_HOST_TEST
        int pidx, st;
        pidx = pw_prn.dest - PW_PRN_LPT1;
        prn_lpt_port = pw_lpt_probe(pidx);
        if (prn_lpt_port == 0) {
            pw_set_status("LPT port not detected");
            return PW_ERR_IO;
        }
        st = pw_lpt_status(prn_lpt_port);
        if (st & 4) { pw_set_status("Printer paper out"); return PW_ERR_IO; }
        if (st & 8) { pw_set_status("Printer offline"); return PW_ERR_IO; }
        if (st & 16) { pw_set_status("Printer error"); return PW_ERR_IO; }
#endif
        prn_is_lpt = 1;
    }

    ovl_prn_sheet_dots(&dw, &dh);

#ifndef PW_HOST_TEST
    /* Release Art-browser thumbnail cache (31 KB) so print band + I/O claim always fits,
     * and pre-fetch lazy font & vector parts BEFORE opening a held write stream on B:! */
    if (pw_thumb_seg != 0) {
        os88_part_drop(PW_PART_THUMB);
        pw_thumb_seg = 0;
        bx_setart2(0);
    }
    pw_ensure_font();
    pw_ensure_fonthd();
    pw_ensure_vec();
    prn_clus_sz = (unsigned)os88_disk_cluster_sectors() * 512;
    if (prn_clus_sz < 512 || prn_clus_sz > 2048) prn_clus_sz = 1024;
    pseg = os88_mem_claim(PW_PBAND_KB);
    prn_io_seg = prn_is_lpt ? 0 : os88_mem_claim(2);
    if (pseg == 0 || (!prn_is_lpt && prn_io_seg == 0)) {
        if (pseg) os88_mem_free(pseg);
        if (prn_io_seg) { os88_mem_free(prn_io_seg); prn_io_seg = 0; }
        pw_set_status("Low memory for print band");
        return PW_ERR_MEM;
    }
    if (!prn_is_lpt) {
        if (pw_prn.out_name[0] == 0)
            os88_strcpy(pw_prn.out_name,
                        pw_prn.dest == PW_PRN_FILE_PBM ? "PRINT.PBM" : "PRINT.PRN", 13);
        /* OSAPI_FILE_WRITE_SEQ requires the file to exist (SPEC.md 18.4.9) */
        if (os88_file_write(pw_prn.out_name, prn_outbuf, 0) != 0) {
            os88_mem_free(pseg);
            os88_mem_free(prn_io_seg); prn_io_seg = 0;
            os88_ferr_text(os88_ferr(), pw_ed.status_msg, 48);
            return PW_ERR_IO;
        }
    }
    os88_fs_op(0, (unsigned)((pto - pfrom + 1) * copies) * 4096);
#else
    prn_clus_sz = 512;
    pseg = pw_host_pband_alloc(PW_PBAND_BYTES);
#endif

    rc = PW_OK;
    if (pw_prn.dest == PW_PRN_FILE_PBM) {
        /* PBM P4 encodes one raster image; export first selected sheet */
        rc = ovl_prn_sheet_pbm(pseg, pfrom - 1, dw, dh);
    } else {
        /* ESC @ : initialize printer once at start of job */
        rc = ovl_prn_byte(0x1B);
        if (rc == PW_OK) rc = ovl_prn_byte('@');
        for (c = 0; c < copies && rc == PW_OK; c++) {
            for (s = pfrom - 1; s <= pto - 1 && rc == PW_OK; s++) {
                int ff;
                ff = 1;
                /* Continuous banner tractor paper omits FF between banner strips */
                if (pw_doc.proj_type == PW_PROJ_BANNER && pw_prn.continuous && s < pto - 1)
                    ff = 0;
                rc = ovl_prn_sheet_escp(pseg, s, dw, dh, ff);
            }
        }
        /* Final ESC @ reset */
        if (rc == PW_OK) {
            ovl_prn_byte(0x1B);
            ovl_prn_byte('@');
        }
    }

    if (rc == PW_OK)
        rc = ovl_prn_flush(1);
    else if (!prn_is_lpt && prn_wseq_tok != 0)
        ovl_prn_flush(1); /* close file handle cleanly on cancel/error */

#ifndef PW_HOST_TEST
    os88_fs_op(0, 0);
    os88_mem_free(pseg);
    if (prn_io_seg) { os88_mem_free(prn_io_seg); prn_io_seg = 0; }
#else
    pw_host_pband_free(pseg);
#endif

    if (rc == PW_ERR_CANCEL)
        pw_set_status(prn_is_lpt ? "Cancelled (partial page)" : "Print cancelled");
    else if (rc != PW_OK)
        pw_set_status("Print/export I/O error");
    else if (pw_prn.dest == PW_PRN_FILE_PBM)
        pw_set_status("Exported PBM image");
    else if (prn_is_lpt)
        pw_set_status("Sent job to printer");
    else
        pw_set_status("Wrote ESC/P spool file");

    return rc;
}
