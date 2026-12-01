/* xc_load.c - depth 2 of the pack reader (XMASTREE-SPEC 4.4, 14.2): the
 * colour-CGA room and tree records of XMCGA.XPK. Colour-CGA lane.
 *
 * Included AFTER apps/xmastree/xt_pack.c, whose xp_room_load / xp_tree_load
 * hand a depth-2 request here (XT_CGA4), so the find, the bracketed reads,
 * the header and record checks, the all-or-nothing swap in xp_load and the
 * scene's hooks are the windowed app's own code. Only what a depth-2 record
 * holds is checked here:
 *   room: the logical meta (4.5), chunk 0 = the 320 x 200 2bpp picture
 *         (16,000 B, linear rows), chunk 1 = the glass mask (logical rows);
 *         decoded into ONE new claim: the picture at paragraph 0, the glass
 *         at paragraph 1000 (xc_glass_seg).
 *   tree: the logical meta (4.6), chunk 0 = a 2bpp sprite record (14.2) of
 *         the tree at x * 5 / 7, y * 25 / 42: wb * 4 == cga_w(meta w) and
 *         h == cga_h(meta h), as tools/os88xmart.py makes it. */

#define XC_TREE_RAW_MAX (4 + 170 * 2 * 44)      /* 172 x 162 is the largest */

/* tools/os88xmart.py's cga_w / cga_h: the screen size of a logical box */
static int xc_cga_w(int w) { return ((w * 5 + 6) / 7 + 3) & ~3; }
static int xc_cga_h(int h) { return (h * 25 + 21) / 42; }

int xc_room_load(int id)
{
    unsigned head, rec, gb, gh, gl, gp, sz;
    int r;
    xp_nb = 0;
    r = xp_locate(XP_KIND_ROOM, id, 2);
    if (r) return r;
    /* ONE claim, as the window's loads (XMASTREE-SPEC 2.1): the picture and
     * the largest glass at its head, the record read into its tail (a
     * sub-segment at a 512-byte boundary, so the int 13h runs stay
     * page-safe), decoded head-ward, then shrunk to picture + glass */
    head = (XC_PIC_PARAS + ((XT_GLASS_MAX + 15) >> 4) + 31) & ~31u;
    xp_nb = os88_mem_claim_p(head + (((xp_ent_len + 511) & 0xFE00u) >> 4));
    if (!xp_nb) return XP_E_NOMEM;
    rec = os88_seg_sub(xp_nb, head, 0);
    r = rec ? XP_OK : XP_E_NOMEM;
    if (!r) r = xp_read_seg(xp_err_pack, xp_ent_sec, rec, 0, xp_ent_len);
    if (!r) r = xp_record_check(rec, 0, xp_ent_len);
    if (!r && (xp_nck != 2 || xp_meta_len > XT_ROOMMETA_MAX || xp_ck[0][1] != XC_PIC_BYTES))
        r = XP_E_DAMAGED;
    if (!r) {
        os88_seg_get(xp_rm, rec, xp_meta_off, xp_meta_len);
        xp_rm_len = xp_meta_len;
        if (xt_room_meta_check(xp_rm, xp_rm_len) != 0 || xp_rm[XT_RM_ID] != id) r = XP_E_DAMAGED;
    }
    gb = xp_rm[XT_RM_GLASS + 4];
    gh = xp_w(xp_rm + XT_RM_GLASS + 6);
    gl = gb * gh;
    if (!r && (xp_ck[1][1] != gl || gl > XT_GLASS_MAX)) r = XP_E_DAMAGED;
    gp = (gl + 15) >> 4;
    if (!r && xt_decomp(rec, xp_cdata, xp_ck[0][0], xp_nb, XC_PIC_BYTES) != 0) r = XP_E_DAMAGED;
    xt_music_tick();
    if (!r && xt_decomp(rec, xp_cdata + xp_ck[0][0], xp_ck[1][0],
                        os88_seg_sub(xp_nb, XC_PIC_PARAS, 0), gl) != 0) r = XP_E_DAMAGED;
    xt_music_tick();                    /* the decode's gap is the load's, not the loop's */
    if (r) { os88_mem_free(xp_nb); xp_nb = 0; return r; }
    sz = os88_mem_regrow_p(xp_nb, XC_PIC_PARAS + gp);
    if (sz) xp_nb = sz;
    return XP_OK;
}

int xc_tree_load(int id)
{
    unsigned rawr, paras, rec, wb, h, sz;
    int r;
    xp_nt = 0;
    r = xp_locate(XP_KIND_TREE, id, 2);
    if (r) return r;
    rawr = (XC_TREE_RAW_MAX + 511) & 0xFE00u;
    paras = (rawr >> 4) + (((xp_ent_len + 511) & 0xFE00u) >> 4);
    xp_nt = os88_mem_claim_p(paras);
    if (!xp_nt) return XP_E_NOMEM;
    rec = os88_seg_sub(xp_nt, rawr >> 4, 0);
    r = rec ? XP_OK : XP_E_NOMEM;
    if (!r) r = xp_read_seg(xp_err_pack, xp_ent_sec, rec, 0, xp_ent_len);
    if (!r) r = xp_record_check(rec, 0, xp_ent_len);
    if (!r && (xp_nck != 1 || xp_meta_len > XT_TREEMETA_MAX || xp_ck[0][1] > XC_TREE_RAW_MAX))
        r = XP_E_DAMAGED;
    if (!r) {
        os88_seg_get(xp_tm, rec, xp_meta_off, xp_meta_len);
        xp_tm_len = xp_meta_len;
        if (xt_tree_meta_check(xp_tm, xp_tm_len) != 0 || xp_tm[XT_TM_ID] != id) r = XP_E_DAMAGED;
    }
    xt_music_tick();
    if (!r && xt_decomp(rec, xp_cdata, xp_ck[0][0], xp_nt, xp_ck[0][1]) != 0) r = XP_E_DAMAGED;
    xt_music_tick();
    if (!r) {
        os88_seg_get(xp_sh, xp_nt, 0, 4);
        wb = xp_sh[0]; h = xp_w(xp_sh + 2);
        sz = 4 + h * wb * 2;
        if (!wb || wb > 44 || !h || h > 170 || !(xp_sh[1] & 2) || sz != xp_ck[0][1]
            || (int)wb * 4 != xc_cga_w((int)xp_w(xp_tm + XT_TM_W))
            || (int)h != xc_cga_h((int)xp_w(xp_tm + XT_TM_H)))
            r = XP_E_DAMAGED;
    }
    if (r) { os88_mem_free(xp_nt); xp_nt = 0; return r; }
    sz = os88_mem_regrow_p(xp_nt, (xp_ck[0][1] + 15) >> 4);
    if (sz) xp_nt = sz;
    return XP_OK;
}

/* A picker's preview: chunk 0 of a room (the picture) or a tree (its sprite)
 * decoded into a claim of its own, the scene untouched. The claim in
 * xc_pre_seg (0 none) is dropped by xc_preview_drop. XP_OK or XP_E_*. */
unsigned xc_pre_seg;
int xc_pre_kind, xc_pre_id;

void xc_preview_drop(void)
{
    if (xc_pre_seg) os88_mem_free(xc_pre_seg);
    xc_pre_seg = 0; xc_pre_kind = 0; xc_pre_id = 0;
}

static int ovl_xc_preview_read(int kind, int id);
int xc_preview_load(int kind, int id)
{
    int r, paused;
    if (xc_pre_seg && xc_pre_kind == kind && xc_pre_id == id) return XP_OK;
    xc_preview_drop();
    xc_band_fix();
    r = xp_locate(kind, id, 2);
    if (r) { xp_err = r; return r; }
    /* as the window's loads (xp_op_begin): the music PAUSES across the
     * read, so a disk call that outlasts a note is silence, not a stuck
     * note; the gaps are counted as a load's */
    xt_loading = 1;
    paused = xa_state() == XA_ST_PLAY;
    if (paused) xa_pause(1);
    r = ovl_xc_preview_read(kind, id);
    if (paused) xa_pause(0);
    xt_loading = 0;
    xp_err = r;                         /* what the interface says (xc_perr) */
    return r;
}

static int ovl_xc_preview_read(int kind, int id)
{
    unsigned head, rec, raw, sz;
    int r;
    /* one claim: the largest chunk 0 at its head (a room's picture), the
     * record in its tail, then shrunk to what chunk 0 was */
    head = (XC_PIC_PARAS + 31) & ~31u;
    if ((XC_TREE_RAW_MAX + 15) >> 4 > head) head = (((XC_TREE_RAW_MAX + 15) >> 4) + 31) & ~31u;
    xc_pre_seg = os88_mem_claim_p(head + (((xp_ent_len + 511) & 0xFE00u) >> 4));
    if (!xc_pre_seg) return XP_E_NOMEM;
    rec = os88_seg_sub(xc_pre_seg, head, 0);
    r = rec ? XP_OK : XP_E_NOMEM;
    if (!r) r = xp_read_seg(xp_err_pack, xp_ent_sec, rec, 0, xp_ent_len);
    if (!r) r = xp_record_check(rec, 0, xp_ent_len);
    raw = xp_ck[0][1];
    if (!r && raw > XC_TREE_RAW_MAX && raw != XC_PIC_BYTES) r = XP_E_DAMAGED;
    xt_music_tick();
    if (!r && xt_decomp(rec, xp_cdata, xp_ck[0][0], xc_pre_seg, raw) != 0) r = XP_E_DAMAGED;
    xt_music_tick();
    if (r) { xc_preview_drop(); return r; }
    sz = os88_mem_regrow_p(xc_pre_seg, (raw + 15) >> 4);
    if (sz) xc_pre_seg = sz;
    os88_mem_movable(xc_pre_seg, 1);
    xc_pre_kind = kind; xc_pre_id = id;
    return XP_OK;
}
