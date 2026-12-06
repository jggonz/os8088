/* pw_render.c - Unified layout & object renderer feeding screen, Print Preview,
 * and 1bpp Epson ESC/P + PBM printer bands (PWX-05..11, PWX-13, PWX-16, PWX-18).
 * #included by printwrk.c (single translation unit).
 */

/* ---- Decorative Borders (16 styles, PWX-07) ----------------------------- */

static void ovl_draw_border(int page)
{
    int bid, bpt, bw, bh, x1, y1, x2, y2, step_x, step_y, x, y, col;
    int art_id;
    bid = (int)pw_doc.pg[page].border_id;
    if (bid <= 0 || bid > PW_BDR_COUNT)
        return;
    bpt = (int)pw_doc.pg[page].border_pt;
    if (bpt < 8) bpt = 18;
    col = (int)pw_doc.pg[page].border_col;
    if (pw_xf.mono) col = 0;

    x1 = pw_tx(pw_doc.margin_x / 2);
    y1 = pw_ty(pw_doc.margin_y / 2);
    x2 = pw_tx(pw_doc.page_w - pw_doc.margin_x / 2);
    y2 = pw_ty(pw_doc.page_h - pw_doc.margin_y / 2);
    if (x1 > x2) { int t = x1; x1 = x2; x2 = t; }
    if (y1 > y2) { int t = y1; y1 = y2; y2 = t; }

    bw = pw_tw(bpt);
    bh = pw_th(bpt);
    if (bw < 6) bw = 6;
    if (bh < 6) bh = 6;

    /* Simple vector borders (styles 7..11, 16) draw super fast crisp rules! */
    if (bid == 7) { /* Simple Line */
        pw_line(x1, y1, x2, y1, col, 1);
        pw_line(x1, y2, x2, y2, col, 1);
        pw_line(x1, y1, x1, y2, col, 1);
        pw_line(x2, y1, x2, y2, col, 1);
        return;
    }
    if (bid == 8 || bid == 9 || bid == 3) { /* Double / Thick-Thin / Certificate */
        int th, g;
        th = (bid == 9) ? 3 : 1;
        g = (bw > 8) ? 4 : 2;
        if (bid == 3 && !pw_xf.mono) col = 1; /* Navy Certificate frame */
        pw_line(x1, y1, x2, y1, col, th);
        pw_line(x1, y2, x2, y2, col, th);
        pw_line(x1, y1, x1, y2, col, th);
        pw_line(x2, y1, x2, y2, col, th);
        pw_line(x1 + g, y1 + g, x2 - g, y1 + g, col, 1);
        pw_line(x1 + g, y2 - g, x2 - g, y2 - g, col, 1);
        pw_line(x1 + g, y1 + g, x1 + g, y2 - g, col, 1);
        pw_line(x2 - g, y1 + g, x2 - g, y2 - g, col, 1);
        if (bid == 3) { /* Certificate corner ornaments */
            int cs;
            cs = g * 2;
            pw_rect_pat(x1, y1, x1 + cs, y1 + cs, col, 15, 0);
            pw_rect_pat(x2 - cs, y1, x2, y1 + cs, col, 15, 0);
            pw_rect_pat(x1, y2 - cs, x1 + cs, y2, col, 15, 0);
            pw_rect_pat(x2 - cs, y2 - cs, x2, y2, col, 15, 0);
        }
        return;
    }
    if (bid == 16) { /* Shadow Box */
        pw_rect_pat(x1 + 3, y2 + 1, x2 + 3, y2 + 3, 8, -1, 0);
        pw_rect_pat(x2 + 1, y1 + 3, x2 + 3, y2 + 3, 8, -1, 0);
        pw_line(x1, y1, x2, y1, col, 2);
        pw_line(x1, y2, x2, y2, col, 2);
        pw_line(x1, y1, x1, y2, col, 2);
        pw_line(x2, y1, x2, y2, col, 2);
        return;
    }

    /* Motif-tiled borders (Floral=1, Stars=2, Ribbons=4, Hearts=5, etc.) */
    art_id = (pw_xf.mono ? PW_BD_MBASE : PW_BD_BASE) + (bid - 1);
    /* Outer hairline for Floral/Stars matching reference card */
    if (bid == 1 || bid == 2) {
        int fc;
        fc = pw_xf.mono ? 0 : 1; /* thin blue outer border line as in reference */
        pw_line(x1 - 2, y1 - 2, x2 + 2, y1 - 2, fc, 1);
        pw_line(x1 - 2, y2 + 2, x2 + 2, y2 + 2, fc, 1);
        pw_line(x1 - 2, y1 - 2, x1 - 2, y2 + 2, fc, 1);
        pw_line(x2 + 2, y1 - 2, x2 + 2, y2 + 2, fc, 1);
    }
    step_x = bw;
    step_y = bh;
    if (step_x < 6) step_x = 6;
    if (step_y < 6) step_y = 6;
    /* Top & bottom edges */
    for (x = x1; x + step_x <= x2 + 2; x += step_x) {
        pw_bdr_tile(pw_core_seg, art_id, x, y1, step_x, step_y);
        pw_bdr_tile(pw_core_seg, art_id, x, y2 - step_y, step_x, step_y);
    }
    /* Right corner fill if gap remains */
    pw_bdr_tile(pw_core_seg, art_id, x2 - step_x, y1, step_x, step_y);
    pw_bdr_tile(pw_core_seg, art_id, x2 - step_x, y2 - step_y, step_x, step_y);
    /* Left & right edges */
    for (y = y1 + step_y; y + step_y <= y2 - step_y + 2; y += step_y) {
        pw_bdr_tile(pw_core_seg, art_id, x1, y, step_x, step_y);
        pw_bdr_tile(pw_core_seg, art_id, x2 - step_x, y, step_x, step_y);
    }
}

/* Pick best optical strike & bank:
 *   target <= 12 px -> PWFONT.BIN   0..7  (Small ~10px hinted; 8 KB fits 256 KB XT!)
 *   target <= 20 px -> PWFONTHD.BIN 0..7  (Medium ~14..16px hinted; fallback PWFONT 0..7)
 *   target >  20 px -> PWFONTHD.BIN 8..15 (Large 24..34px EPX HD; fallback PWFONT 0..7)
 */
static unsigned pw_pick_font(int font_id, int target_h_px, int *out_strike, int *out_is_hd)
{
    int fam;
    fam = font_id & 7;
    if (target_h_px > 12) {
        unsigned hd;
        hd = pw_ensure_fonthd();
        if (hd != 0) {
            if (target_h_px > 20) {
                *out_strike = fam + 8;
                *out_is_hd = 1;
            } else {
                *out_strike = fam;
                *out_is_hd = 0;
            }
            return hd;
        }
    }
    *out_is_hd = 0;
    *out_strike = fam;
    return pw_ensure_font();
}

/* ---- Multiline wrapped & aligned text box renderer (PWX-05) ------------- */

static void pw_render_text_obj(struct pw_obj *o, int idx)
{
    const char *txt;
    unsigned fseg;
    int fh, size_pt, lead_pt, cur_y_pt, line_start, len, i;
    int sc_num, sc_den, fg, rot, overflow, draw_style;
    static int strike, is_hd;

    txt = pw_obj_text_ptr(idx);
    len = (int)o->txt_len;
    if (len <= 0)
        return;

    size_pt = (int)o->size_pt;
    if (size_pt < 8) size_pt = 8;

    /* Optional AutoFit: shrink point size if longest line exceeds box width */
    if (o->style & PW_TS_AUTOFIT) {
        while (size_pt > 8 && pw_str_width_pt((int)o->font, size_pt, (int)o->style, txt, len) > o->w)
            size_pt -= 2;
    }

    lead_pt = pw_muldiv(size_pt, (int)(o->lead_pct ? o->lead_pct : 120), 100);
    if (lead_pt < size_pt) lead_pt = size_pt;

    /* Background fill if set */
    if (o->bg != 0xFF) {
        int bx1, by1, bx2, by2;
        bx1 = pw_tx(o->x); by1 = pw_ty(o->y);
        bx2 = pw_tx(o->x + o->w); by2 = pw_ty(o->y + o->h);
        pw_rect_pat(bx1, by1, bx2, by2, (int)o->bg, 15, (int)o->pat);
    }

    /* Select highest-definition optical strike for exact device pixel height! */
    sc_num = pw_th(size_pt);
    if (sc_num < 4) sc_num = 4;
    fseg = pw_pick_font((int)o->font, sc_num, &strike, &is_hd);
    fh = pw_font_h(fseg, strike);
    if (fh < 6) {
        fseg = pw_ensure_font();
        strike = (int)o->font & 7;
        is_hd = 0;
        fh = pw_font_h(fseg, strike);
        if (fh < 6) fh = 12;
    }
    /* Snap within +/-1 px to exact 1:1 native hinted strike (zero rounding jitter!) */
    if (sc_num >= fh - 1 && sc_num <= fh + 1)
        sc_num = fh;
    sc_den = fh;
    fg = pw_xf.mono ? 0 : (int)o->fg;
    rot = ((int)o->rot + (pw_xf.rot180 ? 2 : 0)) & 3;
    draw_style = (int)o->style;
    /* Script (3) uses genuine italic strikes (serif-i-*.t88) -> avoid double shear */
    if ((o->font & 7) == 3) draw_style &= ~PW_TS_ITALIC;
    /* Banner (4) & Poster (5) use genuine bold strikes -> avoid smearing on large HD strike */
    if (((o->font & 7) == 4 || (o->font & 7) == 5) && is_hd)
        draw_style &= ~PW_TS_BOLD;
    /* Avoid over-bolding tiny preview text (< 13 px) */
    if (sc_num < 13)
        draw_style &= ~PW_TS_BOLD;

    /* Word-wrap & draw lines */
    cur_y_pt = o->y;
    line_start = 0;
    overflow = 0;
    while (line_start < len) {
        int line_end, last_sp, lw_pt, x_pt, cx_pt;
        if (cur_y_pt + size_pt > o->y + o->h + 4) {
            overflow = 1;
            break;
        }
        line_end = line_start;
        last_sp = -1;
        lw_pt = 0;
        while (line_end < len) {
            int ch, cw;
            ch = (unsigned char)txt[line_end];
            if (ch == '\n') break;
            cw = pw_char_adv_seg(fseg, strike, size_pt, draw_style, ch);
            if (lw_pt + cw > o->w && line_end > line_start) {
                if (last_sp > line_start) {
                    line_end = last_sp;
                }
                break;
            }
            if (ch == ' ') last_sp = line_end;
            lw_pt += cw;
            line_end++;
        }
        /* Recompute exact line width for alignment */
        lw_pt = 0;
        for (i = line_start; i < line_end; i++)
            lw_pt += pw_char_adv_seg(fseg, strike, size_pt, draw_style, (unsigned char)txt[i]);
        if (o->align == PW_AL_CENTER)
            x_pt = o->x + (o->w - lw_pt) / 2;
        else if (o->align == PW_AL_RIGHT)
            x_pt = o->x + o->w - lw_pt;
        else
            x_pt = o->x;

        /* Draw glyphs cumulatively in document points (zero rounding drift!) */
        cx_pt = x_pt;
        for (i = line_start; i < line_end; i++) {
            int ch, gx, gy;
            ch = (unsigned char)txt[i];
            if (ch > 32 && ch <= 126) {
                gx = pw_tx(cx_pt);
                gy = pw_ty(cur_y_pt);
                pw_glyph(fseg, strike, ch, gx, gy,
                         sc_num, sc_den, fg, draw_style, rot);
            }
            cx_pt += pw_char_adv_seg(fseg, strike, size_pt, draw_style, ch);
        }

        cur_y_pt += lead_pt;
        line_start = line_end;
        if (line_start < len && (txt[line_start] == '\n' || txt[line_start] == ' '))
            line_start++;
    }

    /* Visible overflow indicator (red/black '+' box at bottom-right, screen only, PWX-05) */
    if (overflow && !pw_xf.is_printer) {
        int ox2, oy2;
        ox2 = pw_tx(o->x + o->w);
        oy2 = pw_ty(o->y + o->h);
        pw_rect_pat(ox2 - 8, oy2 - 8, ox2, oy2, pw_xf.mono ? 0 : 12, 15, 0);
        pw_line(ox2 - 6, oy2 - 4, ox2 - 2, oy2 - 4, 15, 1);
        pw_line(ox2 - 4, oy2 - 6, ox2 - 4, oy2 - 2, 15, 1);
    }
}

/* ---- Calendar Grid Object renderer (PWX-10) ----------------------------- */

static void ovl_render_cal_obj(struct pw_obj *o)
{
    static const char *dow_sun[7] = { "Sun","Mon","Tue","Wed","Thu","Fri","Sat" };
    static const char *dow_mon[7] = { "Mon","Tue","Wed","Thu","Fri","Sat","Sun" };
    static char num[6];
    int rows, fcol, dim, hdr_h, cell_w, cell_h, r, c, day;
    int x1, y1, x2, y2, col, fseg, fh, sc_num;
    int gx, gy;

    rows = pw_cal_row_count(pw_doc.cal_year, (int)pw_doc.cal_month, (int)pw_doc.cal_wstart);
    fcol = pw_cal_first_col(pw_doc.cal_year, (int)pw_doc.cal_month, (int)pw_doc.cal_wstart);
    dim  = pw_days_in_month(pw_doc.cal_year, (int)pw_doc.cal_month);

    x1 = pw_tx(o->x); y1 = pw_ty(o->y);
    x2 = pw_tx(o->x + o->w); y2 = pw_ty(o->y + o->h);
    if (x1 > x2) { int t = x1; x1 = x2; x2 = t; }
    if (y1 > y2) { int t = y1; y1 = y2; y2 = t; }

    hdr_h = (y2 - y1) / 14;
    if (hdr_h < 12) hdr_h = 12;
    if (hdr_h > 32) hdr_h = 32;
    cell_w = (x2 - x1) / 7;
    cell_h = (y2 - y1 - hdr_h) / rows;
    if (cell_w < 8 || cell_h < 8) return;

    col = pw_xf.mono ? 0 : (int)o->fg;
    fseg = (int)pw_ensure_font();
    fh = pw_font_h((unsigned)fseg, 1);
    if (fh < 6) fh = 12;

    /* Day-of-week header bar */
    pw_rect_pat(x1, y1, x1 + cell_w * 7, y1 + hdr_h, pw_xf.mono ? 0 : 1, 15, 0);
    sc_num = (hdr_h * 7) / 10;
    if (sc_num < 10) sc_num = 10;
    if (sc_num > 18) sc_num = 18;
    for (c = 0; c < 7; c++) {
        const char *dn;
        int k;
        dn = pw_doc.cal_wstart ? dow_mon[c] : dow_sun[c];
        gx = x1 + c * cell_w + 4;
        gy = y1 + (hdr_h - sc_num) / 2;
        for (k = 0; dn[k]; k++) {
            pw_glyph((unsigned)fseg, 1, (unsigned char)dn[k], gx, gy, sc_num, fh, 15, PW_TS_BOLD, 0);
            gx += pw_muldiv(pw_font_adv((unsigned)fseg, 1, (unsigned char)dn[k]), sc_num, fh);
        }
    }

    /* Grid lines */
    for (c = 0; c <= 7; c++)
        pw_line(x1 + c * cell_w, y1, x1 + c * cell_w, y1 + hdr_h + rows * cell_h, col, 1);
    for (r = 0; r <= rows; r++)
        pw_line(x1, y1 + hdr_h + r * cell_h, x1 + 7 * cell_w, y1 + hdr_h + r * cell_h, col, 1);

    /* Day numbers and editable day notes */
    sc_num = (cell_h / 4);
    if (sc_num < 11) sc_num = 11;
    if (sc_num > 16) sc_num = 16;
    day = 1;
    for (r = 0; r < rows; r++) {
        for (c = 0; c < 7; c++) {
            int cell_idx, cx, cy, k;
            cell_idx = (r << 3) - r + c;
            if (cell_idx < fcol || day > dim) continue;
            cx = x1 + c * cell_w + 2;
            cy = y1 + hdr_h + r * cell_h + 2;
            os88_utoa((unsigned)day, num);
            gx = cx;
            for (k = 0; num[k]; k++) {
                pw_glyph((unsigned)fseg, 1, (unsigned char)num[k], gx, cy, sc_num, fh, col, PW_TS_BOLD, 0);
                gx += pw_muldiv(pw_font_adv((unsigned)fseg, 1, (unsigned char)num[k]), sc_num, fh);
            }
            /* Day note if present and room */
            if (pw_doc.cal_notes[day - 1][0] != 0 && cell_h >= 16) {
                const char *ns;
                int nsc;
                ns = pw_doc.cal_notes[day - 1];
                nsc = sc_num > 7 ? sc_num - 2 : 6;
                gx = cx;
                gy = cy + sc_num + 1;
                for (k = 0; ns[k] && gx + 4 < x1 + (c + 1) * cell_w; k++) {
                    pw_glyph((unsigned)fseg, 1, (unsigned char)ns[k], gx, gy, nsc, fh, pw_xf.mono ? 0 : 4, 0, 0);
                    gx += pw_muldiv(pw_font_adv((unsigned)fseg, 1, (unsigned char)ns[k]), nsc, fh);
                }
            }
            day++;
        }
    }
}

/* ---- Single object dispatcher ------------------------------------------- */

static void pw_render_obj(int idx)
{
    struct pw_obj *o;
    int x1, y1, x2, y2, dw, dh, rot, flip, fg, bg, th;
    o = &pw_doc.obj[idx];
    if (!(o->flags & PW_OF_VISIBLE))
        return;

    if (o->type == PW_OBJ_TEXT) {
        pw_render_text_obj(o, idx);
        return;
    }
    if (o->type == PW_OBJ_CAL) {
        ovl_render_cal_obj(o);
        return;
    }

    x1 = pw_tx(o->x);
    y1 = pw_ty(o->y);
    x2 = pw_tx(o->x + o->w);
    y2 = pw_ty(o->y + o->h);
    if (x1 > x2) { int t = x1; x1 = x2; x2 = t; }
    if (y1 > y2) { int t = y1; y1 = y2; y2 = t; }
    dw = x2 - x1;
    dh = y2 - y1;
    if (dw < 1) dw = 1;
    if (dh < 1) dh = 1;
    rot = ((int)o->rot + (pw_xf.rot180 ? 2 : 0)) & 3;
    flip = ((o->flags & PW_OF_FLIPH) ? 1 : 0) | ((o->flags & PW_OF_FLIPV) ? 2 : 0);

    if (o->type == PW_OBJ_CLIP) {
        unsigned vseg;
        int cid, tint, vlen;
        cid = (int)o->sub;
        if (cid < 0 || cid >= PW_CLIP_COUNT) return;
        vseg = pw_ensure_vec();
        tint = (o->tint == 0xFF) ? -1 : (int)o->tint;
        vlen = pw_vec_copy(vseg, cid, pw_scratch + 3584, 1024);
        if (vlen > 0)
            ovl_vec_render(pw_scratch + 3584, vlen, x1, y1, dw, dh, flip, rot, tint, pw_xf.mono);
        return;
    }

    if (o->type == PW_OBJ_VEC) {
        int tint;
        if (o->txt_len == 0 || o->txt_off + o->txt_len > pw_svec_used)
            return;
        tint = (o->tint == 0xFF) ? -1 : (int)o->tint;
        ovl_vec_render(pw_svec_buf + o->txt_off, (int)o->txt_len,
                       x1, y1, dw, dh, flip, rot, tint, pw_xf.mono);
        return;
    }

    if (o->type == PW_OBJ_IMPORT) {
        int slot;
        slot = (int)o->sub;
        if (slot < 0 || slot >= PW_MAX_IMPORTS || !pw_doc.imp[slot].used || pw_imp_seg == 0)
            return;
        pw_imp_blit(pw_imp_seg, pw_doc.imp[slot].off,
                    pw_doc.imp[slot].w, pw_doc.imp[slot].h,
                    (int)pw_doc.imp[slot].mask_white,
                    x1, y1, dw, dh, flip, rot);
        return;
    }

    if (o->type == PW_OBJ_SHAPE) {
        fg = pw_xf.mono ? 0 : (int)o->fg;
        bg = (o->bg == 0xFF) ? -1 : (pw_xf.mono ? (int)o->bg : (int)o->bg);
        th = pw_tw((int)o->stroke_pt);
        if (o->stroke_pt > 0 && th < 1) th = 1;
        if (o->sub == PW_SHP_LINE) {
            pw_line(pw_tx(o->x), pw_ty(o->y), pw_tx(o->x + o->w), pw_ty(o->y + o->h), fg, th);
        } else if (o->sub == PW_SHP_ELLIPSE) {
            pw_ellipse((x1 + x2) / 2, (y1 + y2) / 2, dw / 2, dh / 2,
                       o->stroke_pt > 0 ? fg : -1, bg, (int)o->pat, th);
        } else { /* RECT or RRECT */
            if (bg >= 0)
                pw_rect_pat(x1, y1, x2, y2, bg, 15, (int)o->pat);
            if (o->stroke_pt > 0) {
                pw_line(x1, y1, x2, y1, fg, th);
                pw_line(x1, y2, x2, y2, fg, th);
                pw_line(x1, y1, x1, y2, fg, th);
                pw_line(x2, y1, x2, y2, fg, th);
            }
        }
    }
}

/* ---- Selection dashed frame & 8 resize handles (screen only, PWX-04) ---- */

static void pw_draw_sel_handles(int idx)
{
    struct pw_obj *o;
    int x1, y1, x2, y2, mx, my, i;
    static int hx[8], hy[8];
    o = &pw_doc.obj[idx];
    x1 = pw_tx(o->x) - 2;
    y1 = pw_ty(o->y) - 2;
    x2 = pw_tx(o->x + o->w) + 2;
    y2 = pw_ty(o->y + o->h) + 2;
    if (x1 > x2) { int t = x1; x1 = x2; x2 = t; }
    if (y1 > y2) { int t = y1; y1 = y2; y2 = t; }

    /* Crisp dashed selection rectangle (never relies on color alone!) */
    for (i = x1; i <= x2; i += 4) {
        pw_px(i, y1, 0); if (i + 1 <= x2) pw_px(i + 1, y1, 0);
        pw_px(i, y2, 0); if (i + 1 <= x2) pw_px(i + 1, y2, 0);
    }
    for (i = y1; i <= y2; i += 4) {
        pw_px(x1, i, 0); if (i + 1 <= y2) pw_px(x1, i + 1, 0);
        pw_px(x2, i, 0); if (i + 1 <= y2) pw_px(x2, i + 1, 0);
    }
    /* 8 square handles (white fill, black 1px border — matches main-vga.png!) */
    mx = (x1 + x2) / 2;
    my = (y1 + y2) / 2;
    hx[0] = x1; hy[0] = y1;  hx[1] = mx; hy[1] = y1;  hx[2] = x2; hy[2] = y1;
    hx[3] = x2; hy[3] = my;  hx[4] = x2; hy[4] = y2;  hx[5] = mx; hy[5] = y2;
    hx[6] = x1; hy[6] = y2;  hx[7] = x1; hy[7] = my;
    for (i = 0; i < 8; i++) {
        pw_rect_pat(hx[i] - 2, hy[i] - 2, hx[i] + 2, hy[i] + 2, 15, 15, 0);
        pw_line(hx[i] - 2, hy[i] - 2, hx[i] + 2, hy[i] - 2, 0, 1);
        pw_line(hx[i] - 2, hy[i] + 2, hx[i] + 2, hy[i] + 2, 0, 1);
        pw_line(hx[i] - 2, hy[i] - 2, hx[i] - 2, hy[i] + 2, 0, 1);
        pw_line(hx[i] + 2, hy[i] - 2, hx[i] + 2, hy[i] + 2, 0, 1);
    }
}

/* ---- Render one logical page through current pw_xf ---------------------- */

static void pw_render_page(int page, int draw_paper, int draw_handles)
{
    int i, x1, y1, x2, y2;

    if (!pw_xf.is_printer)
        pw_clip_set(pw_xf.clip_x1, pw_xf.clip_y1, pw_xf.clip_x2, pw_xf.clip_y2);

    x1 = pw_tx(0); y1 = pw_ty(0);
    x2 = pw_tx(pw_doc.page_w); y2 = pw_ty(pw_doc.page_h);
    if (x1 > x2) { int t = x1; x1 = x2; x2 = t; }
    if (y1 > y2) { int t = y1; y1 = y2; y2 = t; }

    if (draw_paper && !pw_xf.is_printer) {
        /* Drop shadow behind paper */
        pw_rect_pat(x1 + 3, y2 + 1, x2 + 3, y2 + 3, 8, -1, 0);
        pw_rect_pat(x2 + 1, y1 + 3, x2 + 3, y2 + 3, 8, -1, 0);
        /* Paper sheet */
        pw_rect_pat(x1, y1, x2, y2, pw_xf.mono ? 15 : (int)pw_doc.pg[page].bg_col, 15, 0);
        pw_line(x1, y1, x2, y1, 0, 1);
        pw_line(x1, y2, x2, y2, 0, 1);
        pw_line(x1, y1, x1, y2, 0, 1);
        pw_line(x2, y1, x2, y2, 0, 1);
        /* Optional printable margin guide */
        if (pw_ed.show_margins) {
            int mx1, my1, mx2, my2, k;
            mx1 = pw_tx(pw_doc.margin_x); my1 = pw_ty(pw_doc.margin_y);
            mx2 = pw_tx(pw_doc.page_w - pw_doc.margin_x); my2 = pw_ty(pw_doc.page_h - pw_doc.margin_y);
            for (k = mx1; k <= mx2; k += 6) { pw_px(k, my1, 7); pw_px(k, my2, 7); }
            for (k = my1; k <= my2; k += 6) { pw_px(mx1, k, 7); pw_px(mx2, k, 7); }
        }
    }

    /* Decorative page border */
    ovl_draw_border(page);

    /* All objects on this page in z-order */
    for (i = 0; i < (int)pw_doc.num_objs; i++) {
        if (pw_doc.obj[i].page == (unsigned char)page)
            pw_render_obj(i);
    }

    /* Selection handles & rubber-band drag outline */
    if (draw_handles && !pw_xf.is_printer) {
        for (i = 0; i < (int)pw_doc.num_objs; i++) {
            if (pw_doc.obj[i].page == (unsigned char)page && pw_is_sel(i))
                pw_draw_sel_handles(i);
        }
        if (pw_ed.drag_mode != 0) {
            int rx1, ry1, rx2, ry2;
            if (pw_ed.drag_mode == 3) {
                rx1 = pw_ed.drag_x0; ry1 = pw_ed.drag_y0;
                rx2 = pw_ed.drag_cx; ry2 = pw_ed.drag_cy;
            } else {
                int dx, dy;
                dx = pw_ed.drag_cx - pw_ed.drag_x0;
                dy = pw_ed.drag_cy - pw_ed.drag_y0;
                rx1 = pw_tx(pw_ed.drag_ox) + (pw_ed.drag_mode == 1 ? dx : 0);
                ry1 = pw_ty(pw_ed.drag_oy) + (pw_ed.drag_mode == 1 ? dy : 0);
                rx2 = pw_tx(pw_ed.drag_ox + pw_ed.drag_ow) + dx;
                ry2 = pw_ty(pw_ed.drag_oy + pw_ed.drag_oh) + dy;
            }
            if (rx1 > rx2) { int t = rx1; rx1 = rx2; rx2 = t; }
            if (ry1 > ry2) { int t = ry1; ry1 = ry2; ry2 = t; }
            pw_line(rx1, ry1, rx2, ry1, 1, 1);
            pw_line(rx1, ry2, rx2, ry2, 1, 1);
            pw_line(rx1, ry1, rx1, ry2, 1, 1);
            pw_line(rx2, ry1, rx2, ry2, 1, 1);
        }
    }

    if (!pw_xf.is_printer)
        pw_clip_clear();
}

/* ---- Render one physical imposed sheet (used by BOTH Preview & Printer!) - */
/* Maps sheet (0..sw, 0..sh pt) into device rect (dx, dy, dw, dh px). */
static void ovl_render_sheet(int sheet_idx, int dx, int dy, int dw, int dh,
                             int mono_mode, int is_printer)
{
    static int sw, sh, rx, ry, rw, rh, rot180;
    pw_sheet_size_pt(&sw, &sh);

    if (pw_doc.proj_type == PW_PROJ_CARD && pw_doc.fold_mode != PW_FOLD_NONE) {
        int p, lw, lh;
        if (pw_doc.fold_mode == PW_FOLD_HALF) {
            lw = (sw > sh) ? sw : sh;
            lh = (sw > sh) ? sh : sw;
        } else {
            lw = sw; lh = sh;
        }
        for (p = 0; p < 4; p++) {
            if (!pw_card_impose(sheet_idx, p, &rx, &ry, &rw, &rh, &rot180))
                continue;
            pw_xf.ox = dx + pw_muldiv(rx, dw, lw);
            pw_xf.oy = dy + pw_muldiv(ry, dh, lh);
            pw_xf.sx_num = pw_muldiv(rw, dw, lw);
            pw_xf.sx_den = pw_doc.page_w;
            pw_xf.sy_num = pw_muldiv(rh, dh, lh);
            pw_xf.sy_den = pw_doc.page_h;
            pw_xf.clip_x1 = pw_xf.ox;
            pw_xf.clip_y1 = pw_xf.oy;
            pw_xf.clip_x2 = pw_xf.ox + pw_xf.sx_num - 1;
            pw_xf.clip_y2 = pw_xf.oy + pw_xf.sy_num - 1;
            pw_xf.mono = mono_mode;
            pw_xf.is_printer = is_printer;
            pw_xf.rot180 = rot180;
            pw_xf.pan_w = pw_doc.page_w;
            pw_xf.pan_h = pw_doc.page_h;
            pw_render_page(p, 0, 0);
        }
        /* Fold guides on preview */
        if (!is_printer && pw_prn.show_fold) {
            int k;
            for (k = dy; k < dy + dh; k += 6) pw_px(dx + dw / 2, k, 8);
            if (pw_doc.fold_mode == PW_FOLD_QUARTER)
                for (k = dx; k < dx + dw; k += 6) pw_px(k, dy + dh / 2, 8);
        }
        return;
    }

    if (pw_doc.proj_type == PW_PROJ_LABELS) {
        int i, total, start;
        total = (int)pw_doc.lbl_rows * (int)pw_doc.lbl_cols;
        start = (int)pw_doc.lbl_start - 1;
        if (start < 0) start = 0;
        for (i = start; i < total; i++) {
            if (!pw_label_rect(i, &rx, &ry, &rw, &rh)) continue;
            pw_xf.ox = dx + pw_muldiv(rx, dw, sw);
            pw_xf.oy = dy + pw_muldiv(ry, dh, sh);
            pw_xf.sx_num = pw_muldiv(rw, dw, sw);
            pw_xf.sx_den = pw_doc.page_w;
            pw_xf.sy_num = pw_muldiv(rh, dh, sh);
            pw_xf.sy_den = pw_doc.page_h;
            pw_xf.clip_x1 = pw_xf.ox;
            pw_xf.clip_y1 = pw_xf.oy;
            pw_xf.clip_x2 = pw_xf.ox + pw_xf.sx_num - 1;
            pw_xf.clip_y2 = pw_xf.oy + pw_xf.sy_num - 1;
            pw_xf.mono = mono_mode;
            pw_xf.is_printer = is_printer;
            pw_xf.rot180 = 0;
            pw_xf.pan_w = pw_doc.page_w;
            pw_xf.pan_h = pw_doc.page_h;
            pw_render_page(0, 0, 0);
            if (!is_printer) {
                pw_line(pw_xf.clip_x1, pw_xf.clip_y1, pw_xf.clip_x2, pw_xf.clip_y1, 7, 1);
                pw_line(pw_xf.clip_x1, pw_xf.clip_y2, pw_xf.clip_x2, pw_xf.clip_y2, 7, 1);
                pw_line(pw_xf.clip_x1, pw_xf.clip_y1, pw_xf.clip_x1, pw_xf.clip_y2, 7, 1);
                pw_line(pw_xf.clip_x2, pw_xf.clip_y1, pw_xf.clip_x2, pw_xf.clip_y2, 7, 1);
            }
            if (!pw_doc.lbl_repeat) break;
        }
        return;
    }

    if (pw_doc.proj_type == PW_PROJ_BANNER) {
        /* Banner strip: each sheet renders slice `sheet_idx` of total width */
        int nban, slice_w;
        nban = pw_doc.banner_pages > 0 ? (int)pw_doc.banner_pages : 1;
        slice_w = pw_doc.page_w / nban;
        if (slice_w < 72) slice_w = 72;
        pw_xf.sx_num = dw;
        pw_xf.sx_den = slice_w;
        pw_xf.sy_num = dh;
        pw_xf.sy_den = pw_doc.page_h;
        pw_xf.ox = dx - pw_muldiv(sheet_idx * slice_w, dw, slice_w);
        pw_xf.oy = dy;
        pw_xf.clip_x1 = dx; pw_xf.clip_y1 = dy;
        pw_xf.clip_x2 = dx + dw - 1; pw_xf.clip_y2 = dy + dh - 1;
        pw_xf.mono = mono_mode;
        pw_xf.is_printer = is_printer;
        pw_xf.rot180 = 0;
        pw_xf.pan_w = pw_doc.page_w;
        pw_xf.pan_h = pw_doc.page_h;
        pw_render_page(0, 0, 0);
        return;
    }

    if (pw_doc.proj_type == PW_PROJ_SIGN && (pw_doc.tile_cols > 1 || pw_doc.tile_rows > 1)) {
        int tc, tr, c, r, tile_w, tile_h, ov;
        tc = pw_doc.tile_cols > 0 ? (int)pw_doc.tile_cols : 1;
        tr = pw_doc.tile_rows > 0 ? (int)pw_doc.tile_rows : 1;
        c = sheet_idx % tc;
        r = sheet_idx / tc;
        ov = (int)pw_doc.overlap_pt;
        tile_w = (pw_doc.page_w + (tc - 1) * ov) / tc;
        tile_h = (pw_doc.page_h + (tr - 1) * ov) / tr;
        pw_xf.sx_num = dw; pw_xf.sx_den = tile_w;
        pw_xf.sy_num = dh; pw_xf.sy_den = tile_h;
        pw_xf.ox = dx - pw_muldiv(c * (tile_w - ov), dw, tile_w);
        pw_xf.oy = dy - pw_muldiv(r * (tile_h - ov), dh, tile_h);
        pw_xf.clip_x1 = dx; pw_xf.clip_y1 = dy;
        pw_xf.clip_x2 = dx + dw - 1; pw_xf.clip_y2 = dy + dh - 1;
        pw_xf.mono = mono_mode;
        pw_xf.is_printer = is_printer;
        pw_xf.rot180 = 0;
        pw_xf.pan_w = pw_doc.page_w;
        pw_xf.pan_h = pw_doc.page_h;
        pw_render_page(0, 0, 0);
        if (pw_doc.cut_marks) {
            pw_line(dx, dy + 6, dx + 12, dy + 6, 0, 1);
            pw_line(dx + 6, dy, dx + 6, dy + 12, 0, 1);
            pw_line(dx + dw - 12, dy + dh - 6, dx + dw - 1, dy + dh - 6, 0, 1);
            pw_line(dx + dw - 6, dy + dh - 12, dx + dw - 6, dy + dh - 1, 0, 1);
        }
        return;
    }

    /* Standard 1-to-1 page -> sheet */
    pw_xf.ox = dx;
    pw_xf.oy = dy;
    pw_xf.sx_num = dw;
    pw_xf.sx_den = pw_doc.page_w;
    pw_xf.sy_num = dh;
    pw_xf.sy_den = pw_doc.page_h;
    pw_xf.clip_x1 = dx; pw_xf.clip_y1 = dy;
    pw_xf.clip_x2 = dx + dw - 1; pw_xf.clip_y2 = dy + dh - 1;
    pw_xf.mono = mono_mode;
    pw_xf.is_printer = is_printer;
    pw_xf.rot180 = 0;
    pw_xf.pan_w = pw_doc.page_w;
    pw_xf.pan_h = pw_doc.page_h;
    pw_render_page(sheet_idx < (int)pw_doc.num_pages ? sheet_idx : 0, 0, 0);
}
