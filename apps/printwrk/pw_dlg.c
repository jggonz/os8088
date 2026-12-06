/* pw_dlg.c - All modal dialogs (Project Chooser, Print Preview, Print Setup,
 * Page Setup, Border Picker, Art Picker, Calendar/Label/Banner/Envelope Setup,
 * Object/Text Properties, Help) and menu command dispatcher (PWX-01..20).
 * Lives in the embedded overlay (ovl_*) so resident image stays compact!
 * #included by printwrk.c.
 */

/* Helper: modal centered frame */
static int dlg_x, dlg_y, dlg_w, dlg_h;

static void ovl_dlg_box(int ox, int oy, int w, int h, const char *title)
{
    int maxw, maxh;
    maxw = pw_lay.win_w - 8;
    maxh = pw_lay.win_h - pw_lay.mbar_h - pw_lay.sbar_h - 6;
    if (w > maxw) w = maxw;
    if (h > maxh) h = maxh;
    dlg_w = w; dlg_h = h;
    dlg_x = ox + (pw_lay.win_w - w) / 2;
    dlg_y = oy + pw_lay.mbar_h + (maxh - h) / 2 + 2;
    gk_panel(dlg_x, dlg_y, dlg_w, dlg_h, 16, title, pw_ui_font(), GK_RAISED | GK_SHADOW);
}

/* ---- 1. Project Chooser (PWX-01, matches display-mode-concepts.png!) ---- */
static void ovl_paint_chooser(int ox, int oy)
{
    int f, cw, ch, gx, gy, i, by, dw_req, dh_req, use_lg, sw, sh;
    unsigned cseg;
    f = pw_ui_font();
    if (pw_lay.prof == PW_PROF_CGA) {
        dw_req = 496; dh_req = 156;
    } else if (pw_lay.win_h >= 400) {
        /* VGA 640x480: generous 3x3 grid sized around 112x62 artwork */
        dw_req = 532; dh_req = 344;
    } else {
        /* EGA 640x350 & Hercules 720x348: balanced 3x3 grid around 84x44 artwork */
        dw_req = 484; dh_req = 284;
    }
    ovl_dlg_box(ox, oy, dw_req, dh_req, "New Project");
    gx = dlg_x + 12;
    gy = dlg_y + 22;
    cw = (dlg_w - 24) / 3;
    ch = (dlg_h - 54) / 3;
    if (ch < 26) ch = 26;

    use_lg = (ch >= 82 && pw_lay.bpp >= 4);
    sw = use_lg ? PW_CH_LG_W : PW_CH_MD_W;
    sh = use_lg ? PW_CH_LG_H : PW_CH_MD_H;
    cseg = (ch >= 46) ? pw_choos_seg : 0;
    if (cseg) bx_setart2(cseg);

    for (i = 0; i < PW_PROJ_COUNT; i++) {
        int c, r, x, y, sel, tid, sy;
        c = i % 3; r = i / 3;
        x = gx + c * cw; y = gy + r * ch;
        sel = (pw_ed.ch_proj == i);
        gk_box(x + 2, y + 2, cw - 4, ch - 4, sel ? GK_SUNKEN2 : GK_RAISED,
               sel ? ((pw_lay.bpp >= 4) ? 1 : 0) : gk_role(GK_R_FACE));
        if (ch >= 46 && cseg) {
            if (use_lg) tid = PW_CH_LG_BASE + i;
            else tid = (pw_lay.bpp < 4 ? PW_CH_MM_BASE : PW_CH_MD_BASE) + i;
            sy = y + 3 + (ch - 21 - sh) / 2;
            if (sy < y + 4) sy = y + 4;
            bx_spr(x + (cw - sw) / 2, sy, tid);
            gk_textbox(x + 4, y + ch - 18, cw - 8, 14, pw_proj_names[i], sel ? 15 : 0, f, GK_CENTRE);
        } else {
            gk_textbox(x + 4, y + 4, cw - 8, ch - 8, pw_proj_names[i], sel ? 15 : 0, f, GK_CENTRE);
        }
    }

    if (cseg) bx_setart2(pw_thumb_seg);

    by = dlg_y + dlg_h - 26;
    bx_text(dlg_x + 12, by + 5, "Paper:", 0, f);
    gk_drop(dlg_x + 54, by + 1, 68, 18, pw_ed.ch_paper == 0 ? "Letter" : "A4", f);
    gk_drop(dlg_x + 128, by + 1, 96, 18,
            pw_ed.ch_tmpl == 0 ? "Template 1" : (pw_ed.ch_tmpl == 1 ? "Template 2" : "Blank"), f);
    gk_button(dlg_x + dlg_w - 156, by, 72, 20, "Create", f, GK_B_DEFAULT | GK_B_FLAT);
    gk_button(dlg_x + dlg_w - 80, by, 68, 20, "Cancel", f, GK_B_FLAT);
}

/* ---- 2. Print Preview (PWX-08, PWX-13, matches Hercules concept!) ------- */
static void ovl_paint_preview(int ox, int oy)
{
    static char tmp[32];
    static char num[8];
    int f, px, py, pw, ph, side_w, rx;
    f = pw_ui_font();
    ovl_dlg_box(ox, oy, pw_lay.win_w - 16, pw_lay.win_h - pw_lay.mbar_h - pw_lay.sbar_h - 10,
                "PrintWorks XT - Print Preview");
    side_w = (pw_lay.prof == PW_PROF_CGA) ? 140 : 176;
    px = dlg_x + 10;
    py = dlg_y + 22;
    pw = dlg_w - side_w - 22;
    ph = dlg_h - 32;

    gk_box(px, py, pw, ph, GK_SUNKEN, 7);

    if (pw_doc.proj_type == PW_PROJ_CARD && !pw_prn.preview_sheet) {
        /* Side-by-side Front & Inside card view matching Hercules reference! */
        int hw, hh;
        hw = (pw - 18) / 2;
        hh = ph - 20;
        gk_textbox(px + 6, py + 2, hw, 12, "Front", 0, f, GK_CENTRE);
        gk_textbox(px + 12 + hw, py + 2, hw, 12, "Inside", 0, f, GK_CENTRE);
        bx_fill(px + 6, py + 15, px + 6 + hw - 1, py + 15 + hh - 1, 15);
        bx_fill(px + 12 + hw, py + 15, px + 12 + hw * 2 - 1, py + 15 + hh - 1, 15);
        /* Render Front (page 0) */
        pw_xf.ox = px + 6; pw_xf.oy = py + 15;
        pw_xf.sx_num = hw; pw_xf.sx_den = pw_doc.page_w;
        pw_xf.sy_num = hh; pw_xf.sy_den = pw_doc.page_h;
        pw_xf.clip_x1 = px + 6; pw_xf.clip_y1 = py + 15;
        pw_xf.clip_x2 = px + 5 + hw; pw_xf.clip_y2 = py + 14 + hh;
        pw_xf.mono = (pw_lay.bpp < 4); pw_xf.is_printer = 0; pw_xf.rot180 = 0;
        pw_xf.pan_w = pw_doc.page_w; pw_xf.pan_h = pw_doc.page_h;
        pw_render_page(0, 0, 0);
        /* Render Inside Right (page 2) */
        pw_xf.ox = px + 12 + hw;
        pw_xf.clip_x1 = px + 12 + hw; pw_xf.clip_x2 = px + 11 + hw * 2;
        pw_render_page(2, 0, 0);
    } else {
        /* Physical imposed sheet view using EXACT SAME pw_render_sheet() as printer! */
        int sw_px, sh_px;
        sw_px = pw - 16;
        sh_px = ph - 16;
        bx_fill(px + 8, py + 8, px + 8 + sw_px - 1, py + 8 + sh_px - 1, 15);
        ovl_render_sheet(pw_ed.prev_sheet_idx, px + 8, py + 8, sw_px, sh_px,
                         (pw_lay.bpp < 4), 0);
    }

    /* Right control pane (matching Hercules Print Preview concept!) */
    rx = px + pw + 8;
    bx_text(rx, py + 2, "Printer:", 0, f);
    gk_drop(rx, py + 14, side_w - 8, 17,
            pw_prn.dest == PW_PRN_FILE_ESCP ? "Epson ESC/P File" :
            pw_prn.dest == PW_PRN_FILE_PBM ? "Portable PBM" :
            pw_prn.dest == PW_PRN_LPT1 ? "Epson on LPT1" :
            pw_prn.dest == PW_PRN_LPT2 ? "Epson on LPT2" : "Epson on LPT3", f);
    bx_text(rx, py + 36, "Quality:", 0, f);
    gk_radio(rx + 2, py + 50, 10, pw_prn.quality == PW_QUAL_STD);
    bx_text(rx + 16, py + 50, "Graphics 60dpi", 0, f);
    gk_radio(rx + 2, py + 64, 10, pw_prn.quality == PW_QUAL_HIGH);
    bx_text(rx + 16, py + 64, "High 120dpi", 0, f);
    gk_radio(rx + 2, py + 78, 10, pw_prn.quality == PW_QUAL_DRAFT);
    bx_text(rx + 16, py + 78, "Draft Fast", 0, f);

    os88_strcpy(tmp, "Copies: ", 32);
    os88_utoa((unsigned)pw_prn.copies, num);
    os88_strcpy(tmp + os88_strlen(tmp), num, 16);
    gk_button(rx, py + 96, side_w - 8, 17, tmp, f, GK_B_FLAT);

    gk_check(rx + 2, py + 118, 11, pw_prn.preview_sheet, 0);
    bx_text(rx + 16, py + 118, "Sheet Imposition", 0, f);

    if (pw_check_printable(pw_ed.cur_page) > 0 && ph >= 165)
        bx_text(rx, py + 134, "! Outside margins", (pw_lay.bpp >= 4) ? 4 : 0, f);

    gk_button(rx, dlg_y + dlg_h - 28, (side_w - 14) / 2, 20, "Print", f, GK_B_DEFAULT | GK_B_FLAT);
    gk_button(rx + (side_w - 6) / 2, dlg_y + dlg_h - 28, (side_w - 14) / 2, 20, "Close", f, GK_B_FLAT);
}

/* ---- 3. Border Picker (16 styles, PWX-07) ------------------------------- */
static void ovl_paint_border_dlg(int ox, int oy)
{
    int f, i, cw, ch, gx, gy;
    f = pw_ui_font();
    ovl_dlg_box(ox, oy, 420, (pw_lay.prof == PW_PROF_CGA) ? 148 : 240, "Choose Page Border");
    gx = dlg_x + 10; gy = dlg_y + 22;
    cw = (dlg_w - 20) / 4;
    ch = (dlg_h - 52) / 5;
    if (ch < 18) ch = 18;
    for (i = 0; i <= PW_BDR_COUNT; i++) {
        int c, r, x, y, sel;
        c = i % 4; r = i / 4;
        x = gx + c * cw; y = gy + r * ch;
        sel = ((int)pw_doc.pg[pw_ed.cur_page].border_id == i);
        gk_button(x + 2, y + 2, cw - 4, ch - 4, pw_bdr_names[i], f,
                  (sel ? GK_B_FOCUS : 0) | GK_B_FLAT);
    }
    gk_button(dlg_x + dlg_w - 76, dlg_y + dlg_h - 24, 66, 18, "Done", f, GK_B_DEFAULT | GK_B_FLAT);
}

/* ---- 4. Art Picker Modal (for CGA & F3 Art, PWX-06) --------------------- */
static void ovl_paint_art_dlg(int ox, int oy)
{
    int f, i, cw, ch, gx, gy;
    f = pw_ui_font();
    ovl_dlg_box(ox, oy, 440, (pw_lay.prof == PW_PROF_CGA) ? 148 : 230, "Insert Clipart (F3)");
    gk_drop(dlg_x + 10, dlg_y + 20, 150, 17, pw_cat_names[pw_ed.art_cat], f);
    gk_button(dlg_x + 168, dlg_y + 20, 96, 17, "Next Category", f, GK_B_FLAT);
    pw_ensure_thumb();
    gx = dlg_x + 10; gy = dlg_y + 42;
    cw = (dlg_w - 20) / 4;
    ch = (dlg_h - 70) / 2;
    if (ch < 28) ch = 28;
    for (i = 0; i < 8; i++) {
        int c, r, x, y, tid;
        c = i % 4; r = i / 4;
        x = gx + c * cw; y = gy + r * ch;
        gk_box(x + 2, y + 2, cw - 4, ch - 4, GK_SUNKEN, 15);
        tid = (pw_lay.bpp < 4 ? PW_TH_MBASE : PW_TH_BASE) + pw_ed.art_cat * 8 + i;
        bx_spr(x + (cw - 24) / 2, y + (ch - 20) / 2, tid);
    }
    gk_button(dlg_x + dlg_w - 76, dlg_y + dlg_h - 24, 66, 18, "Close", f, GK_B_FLAT);
}

/* ---- 5. Setup / Properties / Help Dialogs ------------------------------- */
static void ovl_paint_setup_dlg(int ox, int oy)
{
    static char line[48];
    static char num[8];
    int f, y;
    f = pw_ui_font();

    if (pw_ed.view == PW_VIEW_PRINT) {
        ovl_dlg_box(ox, oy, 380, (pw_lay.prof == PW_PROF_CGA) ? 148 : 220, "Print Setup (F9)");
        y = dlg_y + 22;
        bx_text(dlg_x + 12, y, "Destination:", 0, f);
        gk_drop(dlg_x + 104, y - 2, 160, 17,
                pw_prn.dest == PW_PRN_FILE_ESCP ? "File: ESC/P (.PRN)" :
                pw_prn.dest == PW_PRN_FILE_PBM ? "File: PBM (.PBM)" :
                pw_prn.dest == PW_PRN_LPT1 ? "Hardware LPT1" :
                pw_prn.dest == PW_PRN_LPT2 ? "Hardware LPT2" : "Hardware LPT3", f);
        y += 22;
        bx_text(dlg_x + 12, y, "Quality:", 0, f);
        gk_drop(dlg_x + 104, y - 2, 160, 17,
                pw_prn.quality == PW_QUAL_STD ? "Epson 60 DPI Std" :
                pw_prn.quality == PW_QUAL_HIGH ? "Epson 120 DPI High" : "Draft 60 DPI Fast", f);
        y += 22;
        os88_strcpy(line, "Copies: ", 48);
        os88_utoa((unsigned)pw_prn.copies, num);
        os88_strcpy(line + os88_strlen(line), num, 12);
        gk_button(dlg_x + 12, y, 110, 18, line, f, GK_B_FLAT);
        os88_strcpy(line, "Sheets: 1..", 48);
        os88_utoa((unsigned)pw_total_sheets(), num);
        os88_strcpy(line + os88_strlen(line), num, 12);
        bx_text(dlg_x + 132, y + 4, line, 0, f);
        y += 22;
        gk_check(dlg_x + 12, y, 12, pw_prn.continuous, 0);
        bx_text(dlg_x + 28, y + 1, "Continuous tractor paper (banners)", 0, f);
        y += 20;
        bx_text(dlg_x + 12, y, "Output file: PRINT.PRN / PRINT.PBM (Esc cancels)", 0, PW_F_DLG08);
        gk_button(dlg_x + dlg_w - 156, dlg_y + dlg_h - 26, 72, 20, "Print Now", f, GK_B_DEFAULT | GK_B_FLAT);
        gk_button(dlg_x + dlg_w - 78, dlg_y + dlg_h - 26, 66, 20, "Cancel", f, GK_B_FLAT);
        return;
    }

    if (pw_ed.view == PW_VIEW_PAGESET) {
        ovl_dlg_box(ox, oy, 360, (pw_lay.prof == PW_PROF_CGA) ? 144 : 196, "Page Setup");
        y = dlg_y + 24;
        gk_button(dlg_x + 14, y, 150, 18, pw_doc.paper_kind == 0 ? "Paper: Letter" : "Paper: A4", f, GK_B_FLAT);
        gk_button(dlg_x + 174, y, 160, 18, pw_doc.orient ? "Orient: Landscape" : "Orient: Portrait", f, GK_B_FLAT);
        y += 24;
        gk_button(dlg_x + 14, y, 150, 18,
                  pw_doc.fold_mode == 0 ? "Fold: None" :
                  pw_doc.fold_mode == 1 ? "Fold: Half-Fold" : "Fold: Quarter-Fold", f, GK_B_FLAT);
        gk_button(dlg_x + 174, y, 160, 18, pw_ed.grid_snap ? "Grid Snap: 0.25 in" : "Grid Snap: Off", f, GK_B_FLAT);
        y += 24;
        os88_strcpy(line, "Margins: ", 48);
        os88_utoa((unsigned)pw_doc.margin_x, num);
        os88_strcpy(line + os88_strlen(line), num, 10);
        os88_strcpy(line + os88_strlen(line), " pt", 8);
        gk_button(dlg_x + 14, y, 150, 18, line, f, GK_B_FLAT);
        gk_button(dlg_x + dlg_w - 78, dlg_y + dlg_h - 26, 66, 20, "Done", f, GK_B_DEFAULT | GK_B_FLAT);
        return;
    }

    if (pw_ed.view == PW_VIEW_CALSET) {
        ovl_dlg_box(ox, oy, 340, (pw_lay.prof == PW_PROF_CGA) ? 140 : 180, "Calendar Setup");
        y = dlg_y + 24;
        os88_strcpy(line, "Year: ", 48); os88_utoa((unsigned)pw_doc.cal_year, num);
        os88_strcpy(line + 6, num, 10);
        gk_button(dlg_x + 14, y, 140, 18, line, f, GK_B_FLAT);
        gk_button(dlg_x + 164, y, 150, 18, pw_month_names[(pw_doc.cal_month - 1) % 12], f, GK_B_FLAT);
        y += 26;
        gk_button(dlg_x + 14, y, 160, 18, pw_doc.cal_wstart ? "Week: Monday" : "Week: Sunday", f, GK_B_FLAT);
        gk_button(dlg_x + dlg_w - 78, dlg_y + dlg_h - 26, 66, 20, "Done", f, GK_B_DEFAULT | GK_B_FLAT);
        return;
    }

    if (pw_ed.view == PW_VIEW_LBLSET || pw_ed.view == PW_VIEW_BANSET || pw_ed.view == PW_VIEW_ENVSET) {
        ovl_dlg_box(ox, oy, 360, (pw_lay.prof == PW_PROF_CGA) ? 140 : 176,
                    pw_ed.view == PW_VIEW_LBLSET ? "Label Sheet Setup" :
                    pw_ed.view == PW_VIEW_BANSET ? "Banner / Poster Setup" : "Envelope Setup");
        y = dlg_y + 24;
        if (pw_ed.view == PW_VIEW_LBLSET) {
            os88_strcpy(line, "Rows: ", 48); os88_utoa((unsigned)pw_doc.lbl_rows, num); os88_strcpy(line + 6, num, 6);
            gk_button(dlg_x + 14, y, 110, 18, line, f, GK_B_FLAT);
            os88_strcpy(line, "Cols: ", 48); os88_utoa((unsigned)pw_doc.lbl_cols, num); os88_strcpy(line + 6, num, 6);
            gk_button(dlg_x + 134, y, 110, 18, line, f, GK_B_FLAT);
            y += 24;
            os88_strcpy(line, "Start Label #: ", 48); os88_utoa((unsigned)pw_doc.lbl_start, num); os88_strcpy(line + 15, num, 6);
            gk_button(dlg_x + 14, y, 150, 18, line, f, GK_B_FLAT);
            gk_button(dlg_x + 174, y, 150, 18, pw_doc.lbl_repeat ? "Mode: Repeat All" : "Mode: Single", f, GK_B_FLAT);
        } else if (pw_ed.view == PW_VIEW_BANSET) {
            os88_strcpy(line, "Banner Pages: ", 48); os88_utoa((unsigned)pw_doc.banner_pages, num); os88_strcpy(line + 14, num, 6);
            gk_button(dlg_x + 14, y, 150, 18, line, f, GK_B_FLAT);
            gk_button(dlg_x + 174, y, 150, 18, pw_doc.banner_cont ? "Feed: Continuous" : "Feed: Cut Sheet", f, GK_B_FLAT);
            y += 24;
            os88_strcpy(line, "Poster Grid: ", 48); os88_utoa((unsigned)pw_doc.tile_cols, num); os88_strcpy(line + 13, num, 6);
            os88_strcpy(line + os88_strlen(line), "x", 4);
            os88_utoa((unsigned)pw_doc.tile_rows, num); os88_strcpy(line + os88_strlen(line), num, 6);
            gk_button(dlg_x + 14, y, 150, 18, line, f, GK_B_FLAT);
            gk_button(dlg_x + 174, y, 150, 18, pw_doc.cut_marks ? "Cut Marks: On" : "Cut Marks: Off", f, GK_B_FLAT);
        } else {
            gk_button(dlg_x + 14, y, 220, 18,
                      pw_doc.env_feed == 0 ? "Feed: Center Landscape" :
                      pw_doc.env_feed == 1 ? "Feed: Left Landscape" : "Feed: Portrait", f, GK_B_FLAT);
        }
        gk_button(dlg_x + dlg_w - 78, dlg_y + dlg_h - 26, 66, 20, "Done", f, GK_B_DEFAULT | GK_B_FLAT);
        return;
    }

    if (pw_ed.view == PW_VIEW_OBJPROP || pw_ed.view == PW_VIEW_TEXTEDIT) {
        struct pw_obj *o;
        o = (pw_ed.sel_primary >= 0) ? &pw_doc.obj[pw_ed.sel_primary] : 0;
        ovl_dlg_box(ox, oy, 380, (pw_lay.prof == PW_PROF_CGA) ? 142 : 196,
                    pw_ed.view == PW_VIEW_TEXTEDIT ? "Edit Text (Type & Enter)" : "Object Properties");
        y = dlg_y + 22;
        if (o == 0) {
            bx_text(dlg_x + 14, y, "No object selected.", 0, f);
        } else if (pw_ed.view == PW_VIEW_TEXTEDIT && o->type == PW_OBJ_TEXT) {
            gk_box(dlg_x + 12, y, dlg_w - 24, 56, GK_SUNKEN, 15);
            bx_text(dlg_x + 16, y + 6, pw_obj_text_ptr(pw_ed.sel_primary), 0, f);
            bx_text(dlg_x + 12, y + 64, "Type directly to edit; Backspace deletes; Esc/Done closes.", 0, PW_F_DLG08);
        } else {
            os88_strcpy(line, "X:", 48); os88_itoa(o->x, num); os88_strcpy(line + 2, num, 8);
            os88_strcpy(line + os88_strlen(line), " Y:", 6); os88_itoa(o->y, num); os88_strcpy(line + os88_strlen(line), num, 8);
            os88_strcpy(line + os88_strlen(line), " W:", 6); os88_itoa(o->w, num); os88_strcpy(line + os88_strlen(line), num, 8);
            os88_strcpy(line + os88_strlen(line), " H:", 6); os88_itoa(o->h, num); os88_strcpy(line + os88_strlen(line), num, 8);
            bx_text(dlg_x + 14, y, line, 0, f); y += 20;
            gk_button(dlg_x + 14, y, 80, 18, "Rot +90", f, GK_B_FLAT);
            gk_button(dlg_x + 100, y, 80, 18, "Flip H", f, GK_B_FLAT);
            gk_button(dlg_x + 186, y, 80, 18, "Flip V", f, GK_B_FLAT);
            y += 24;
            gk_button(dlg_x + 14, y, 80, 18, "W +18", f, GK_B_FLAT);
            gk_button(dlg_x + 100, y, 80, 18, "W -18", f, GK_B_FLAT);
            gk_button(dlg_x + 186, y, 80, 18, "H +18", f, GK_B_FLAT);
            gk_button(dlg_x + 272, y, 80, 18, "H -18", f, GK_B_FLAT);
        }
        gk_button(dlg_x + dlg_w - 78, dlg_y + dlg_h - 26, 66, 20, "Done", f, GK_B_DEFAULT | GK_B_FLAT);
        return;
    }

    /* PW_VIEW_HELP (PWX-20) */
    ovl_dlg_box(ox, oy, 460, (pw_lay.prof == PW_PROF_CGA) ? 148 : 240, "PrintWorks XT Help (F1)");
    y = dlg_y + 22;
    if (pw_ed.help_page == 0) {
        bx_text(dlg_x + 12, y, "Quick Start & Keyboard Shortcuts:", 0, f); y += 16;
        bx_text(dlg_x + 12, y, "F1 Help | F2 Save | F3 Clipart | F5 Preview | F9 Print", 0, PW_F_DLG08); y += 14;
        bx_text(dlg_x + 12, y, "Tab: cycle objects | Arrows: nudge 6pt | Del: delete", 0, PW_F_DLG08); y += 14;
        bx_text(dlg_x + 12, y, "Ctrl+Z Undo | Ctrl+Y Redo | Ctrl+C/X/V Copy/Cut/Paste", 0, PW_F_DLG08); y += 14;
        bx_text(dlg_x + 12, y, "Ctrl+N New Project | Ctrl+O Open | Esc Cancel drag/dlg", 0, PW_F_DLG08);
    } else {
        bx_text(dlg_x + 12, y, "Printing, Folding & Memory Guide:", 0, f); y += 16;
        bx_text(dlg_x + 12, y, "Quarter-Fold Cards: print 1 sheet, fold top down then half.", 0, PW_F_DLG08); y += 14;
        bx_text(dlg_x + 12, y, "Half-Fold Cards: print Sheet 1, reinsert reversed for Sheet 2.", 0, PW_F_DLG08); y += 14;
        bx_text(dlg_x + 12, y, "Print Setup supports Epson ESC/P (.PRN), PBM, and LPT1..3.", 0, PW_F_DLG08); y += 14;
        bx_text(dlg_x + 12, y, "Saves use temp+backup safety. Full undo on 640K XT.", 0, PW_F_DLG08);
    }
    gk_button(dlg_x + 12, dlg_y + dlg_h - 26, 96, 20, "Next Page", f, GK_B_FLAT);
    gk_button(dlg_x + dlg_w - 78, dlg_y + dlg_h - 26, 66, 20, "Close", f, GK_B_DEFAULT | GK_B_FLAT);
}

static void ovl_paint_modal(int ox, int oy)
{
    if (pw_ed.view == PW_VIEW_CHOOSER) ovl_paint_chooser(ox, oy);
    else if (pw_ed.view == PW_VIEW_PREVIEW) ovl_paint_preview(ox, oy);
    else if (pw_ed.view == PW_VIEW_BORDER) ovl_paint_border_dlg(ox, oy);
    else if (pw_ed.view == PW_VIEW_ARTPICK) ovl_paint_art_dlg(ox, oy);
    else ovl_paint_setup_dlg(ox, oy);
}

static void ovl_click_modal(int mx, int my)
{
    /* Convert window-relative (mx, my) into modal-relative coords using last dlg_x/y */
    int dx, dy;
    static struct os88_pt org;
    os88_wm_content(pw_ed.win, &org);
    dx = (org.x + mx) - dlg_x;
    dy = (org.y + my) - dlg_y;

    if (pw_ed.view == PW_VIEW_CHOOSER) {
        int cw, ch, by;
        cw = (dlg_w - 24) / 3;
        ch = (dlg_h - 54) / 3;
        if (ch < 26) ch = 26;
        by = dlg_h - 26;
        if (dy >= 22 && dy < 22 + 3 * ch && dx >= 12 && dx < 12 + 3 * cw) {
            int c, r;
            c = (dx - 12) / cw; r = (dy - 22) / ch;
            pw_ed.ch_proj = r * 3 + c;
            return;
        }
        if (dy >= by - 2) {
            if (dx >= 54 && dx < 124) pw_ed.ch_paper ^= 1;
            else if (dx >= 128 && dx < 226) pw_ed.ch_tmpl = (pw_ed.ch_tmpl + 1) % 3;
            else if (dx >= dlg_w - 156 && dx < dlg_w - 82) {
                ovl_load_template(pw_ed.ch_proj, pw_ed.ch_tmpl, pw_ed.ch_paper, pw_ed.ch_orient);
                pw_ed.view = PW_VIEW_EDITOR;
            } else if (dx >= dlg_w - 80) {
                pw_ed.view = PW_VIEW_EDITOR;
            }
        }
        return;
    }

    if (pw_ed.view == PW_VIEW_PREVIEW) {
        int side_w, rx;
        side_w = (pw_lay.prof == PW_PROF_CGA) ? 140 : 176;
        rx = dlg_w - side_w - 4;
        if (dx >= rx) {
            if (dy >= 34 && dy < 54) pw_prn.dest = (pw_prn.dest + 1) % 5;
            else if (dy >= 68 && dy < 84) pw_prn.quality = PW_QUAL_STD;
            else if (dy >= 84 && dy < 98) pw_prn.quality = PW_QUAL_HIGH;
            else if (dy >= 98 && dy < 114) pw_prn.quality = PW_QUAL_DRAFT;
            else if (dy >= 116 && dy < 134) pw_prn.copies = (pw_prn.copies % 9) + 1;
            else if (dy >= 136 && dy < 154) pw_prn.preview_sheet ^= 1;
            else if (dy >= dlg_h - 30) {
                if (dx < rx + (side_w - 6) / 2) {
                    pw_ed.view = PW_VIEW_EDITOR;
                    ovl_print_run();
                } else {
                    pw_ed.view = PW_VIEW_EDITOR;
                }
            }
        }
        return;
    }

    if (pw_ed.view == PW_VIEW_BORDER) {
        int cw, ch;
        cw = (dlg_w - 20) / 4;
        ch = (dlg_h - 52) / 5;
        if (ch < 18) ch = 18;
        if (dy >= 22 && dy < 22 + 5 * ch && dx >= 10 && dx < 10 + 4 * cw) {
            int i;
            i = ((dy - 22) / ch) * 4 + (dx - 10) / cw;
            if (i >= 0 && i <= PW_BDR_COUNT) {
                pw_undo_push();
                pw_doc.pg[pw_ed.cur_page].border_id = (unsigned char)i;
                pw_update_title();
            }
        } else if (dy >= dlg_h - 28) {
            pw_ed.view = PW_VIEW_EDITOR;
        }
        return;
    }

    if (pw_ed.view == PW_VIEW_ARTPICK) {
        int cw, ch;
        if (dy >= 20 && dy < 38) {
            pw_ed.art_cat = (pw_ed.art_cat + 1) % PW_CAT_COUNT;
            return;
        }
        cw = (dlg_w - 20) / 4;
        ch = (dlg_h - 70) / 2;
        if (ch < 28) ch = 28;
        if (dy >= 42 && dy < 42 + 2 * ch && dx >= 10 && dx < 10 + 4 * cw) {
            int i;
            i = ((dy - 42) / ch) * 4 + (dx - 10) / cw;
            pw_insert_clipart(pw_ed.art_cat * 8 + i);
            pw_ed.view = PW_VIEW_EDITOR;
            return;
        }
        if (dy >= dlg_h - 28) pw_ed.view = PW_VIEW_EDITOR;
        return;
    }

    if (pw_ed.view == PW_VIEW_PRINT) {
        if (dy >= 18 && dy < 40) pw_prn.dest = (pw_prn.dest + 1) % 5;
        else if (dy >= 42 && dy < 62) pw_prn.quality = (pw_prn.quality + 1) % 3;
        else if (dy >= 64 && dy < 84) pw_prn.copies = (pw_prn.copies % 9) + 1;
        else if (dy >= 86 && dy < 106) pw_prn.continuous ^= 1;
        else if (dy >= dlg_h - 28) {
            if (dx >= dlg_w - 156 && dx < dlg_w - 82) {
                pw_ed.view = PW_VIEW_EDITOR;
                ovl_print_run();
            } else {
                pw_ed.view = PW_VIEW_EDITOR;
            }
        }
        return;
    }

    if (pw_ed.view == PW_VIEW_PAGESET) {
        if (dy >= 24 && dy < 44) {
            pw_undo_push();
            if (dx < 170) {
                pw_doc.paper_kind = (pw_doc.paper_kind == PW_PAPER_LETTER) ? PW_PAPER_A4 : PW_PAPER_LETTER;
                pw_doc.page_w = pw_doc.paper_kind ? 595 : 612;
                pw_doc.page_h = pw_doc.paper_kind ? 842 : 792;
            } else {
                int t;
                pw_doc.orient ^= 1;
                t = pw_doc.page_w; pw_doc.page_w = pw_doc.page_h; pw_doc.page_h = t;
            }
        } else if (dy >= 48 && dy < 68) {
            if (dx < 170) { pw_undo_push(); pw_doc.fold_mode = (pw_doc.fold_mode + 1) % 3; }
            else pw_ed.grid_snap = pw_ed.grid_snap ? 0 : 18;
        } else if (dy >= 72 && dy < 92) {
            pw_undo_push();
            pw_doc.margin_x = (pw_doc.margin_x == 36) ? 18 : (pw_doc.margin_x == 18) ? 54 : 36;
            pw_doc.margin_y = pw_doc.margin_x;
        } else if (dy >= dlg_h - 28) {
            pw_ed.view = PW_VIEW_EDITOR;
        }
        return;
    }

    if (pw_ed.view == PW_VIEW_CALSET) {
        if (dy >= 24 && dy < 44) {
            pw_undo_push();
            if (dx < 160) pw_doc.cal_year = (pw_doc.cal_year >= 2035) ? 1986 : pw_doc.cal_year + 1;
            else pw_doc.cal_month = (pw_doc.cal_month % 12) + 1;
        } else if (dy >= 50 && dy < 70) {
            pw_undo_push();
            pw_doc.cal_wstart ^= 1;
        } else if (dy >= dlg_h - 28) {
            pw_ed.view = PW_VIEW_EDITOR;
        }
        return;
    }

    if (pw_ed.view == PW_VIEW_LBLSET) {
        if (dy >= 24 && dy < 44) {
            pw_undo_push();
            if (dx < 130) pw_doc.lbl_rows = (pw_doc.lbl_rows % 8) + 1;
            else pw_doc.lbl_cols = (pw_doc.lbl_cols % 4) + 1;
        } else if (dy >= 48 && dy < 68) {
            pw_undo_push();
            if (dx < 170) pw_doc.lbl_start = (pw_doc.lbl_start % (pw_doc.lbl_rows * pw_doc.lbl_cols)) + 1;
            else pw_doc.lbl_repeat ^= 1;
        } else if (dy >= dlg_h - 28) pw_ed.view = PW_VIEW_EDITOR;
        return;
    }

    if (pw_ed.view == PW_VIEW_BANSET) {
        if (dy >= 24 && dy < 44) {
            pw_undo_push();
            if (dx < 170) pw_doc.banner_pages = (pw_doc.banner_pages % 6) + 1;
            else pw_doc.banner_cont ^= 1;
        } else if (dy >= 48 && dy < 68) {
            pw_undo_push();
            if (dx < 170) { pw_doc.tile_cols = (pw_doc.tile_cols % 3) + 1; pw_doc.tile_rows = pw_doc.tile_cols; }
            else pw_doc.cut_marks ^= 1;
        } else if (dy >= dlg_h - 28) pw_ed.view = PW_VIEW_EDITOR;
        return;
    }

    if (pw_ed.view == PW_VIEW_ENVSET) {
        if (dy >= 24 && dy < 44) { pw_undo_push(); pw_doc.env_feed = (pw_doc.env_feed + 1) % 3; }
        else if (dy >= dlg_h - 28) pw_ed.view = PW_VIEW_EDITOR;
        return;
    }

    if (pw_ed.view == PW_VIEW_OBJPROP && pw_ed.sel_primary >= 0) {
        struct pw_obj *o;
        o = &pw_doc.obj[pw_ed.sel_primary];
        if (dy >= 42 && dy < 62) {
            pw_undo_push();
            if (dx < 96) o->rot = (o->rot + 1) & 3;
            else if (dx < 182) o->flags ^= PW_OF_FLIPH;
            else o->flags ^= PW_OF_FLIPV;
        } else if (dy >= 66 && dy < 86) {
            pw_undo_push();
            if (dx < 96) o->w += 18;
            else if (dx < 182) { if (o->w > 36) o->w -= 18; }
            else if (dx < 268) o->h += 18;
            else { if (o->h > 36) o->h -= 18; }
        } else if (dy >= dlg_h - 28) pw_ed.view = PW_VIEW_EDITOR;
        return;
    }

    if (pw_ed.view == PW_VIEW_HELP) {
        if (dy >= dlg_h - 28 && dx < 120) pw_ed.help_page ^= 1;
        else if (dy >= dlg_h - 28) pw_ed.view = PW_VIEW_EDITOR;
        return;
    }

    if (dy >= dlg_h - 28)
        pw_ed.view = PW_VIEW_EDITOR;
}

static void ovl_key_modal(int ascii, int scan)
{
    if (ascii == 27) { /* ESC cancels modal cleanly without modifying doc */
        pw_ed.view = PW_VIEW_EDITOR;
        return;
    }
    if (pw_ed.view == PW_VIEW_CHOOSER) {
        if (scan == 0x4B) pw_ed.ch_proj = (pw_ed.ch_proj + 8) % 9;      /* Left */
        else if (scan == 0x4D) pw_ed.ch_proj = (pw_ed.ch_proj + 1) % 9; /* Right */
        else if (scan == 0x48) pw_ed.ch_proj = (pw_ed.ch_proj + 6) % 9; /* Up */
        else if (scan == 0x50) pw_ed.ch_proj = (pw_ed.ch_proj + 3) % 9; /* Down */
        else if (ascii == '\t') pw_ed.ch_tmpl = (pw_ed.ch_tmpl + 1) % 3;
        else if (ascii == '\r' || ascii == '\n' || ascii == ' ') {
            ovl_load_template(pw_ed.ch_proj, pw_ed.ch_tmpl, pw_ed.ch_paper, pw_ed.ch_orient);
            pw_ed.view = PW_VIEW_EDITOR;
        }
        return;
    }
    if (pw_ed.view == PW_VIEW_TEXTEDIT && pw_ed.sel_primary >= 0) {
        if (ascii == '\r') { pw_ed.view = PW_VIEW_EDITOR; return; }
        if (ascii == 8 || (ascii >= 32 && ascii <= 126)) {
            pw_undo_push();
            pw_obj_edit_char(pw_ed.sel_primary, pw_ed.txt_cursor, ascii);
            pw_update_title();
        }
        return;
    }
    if (pw_ed.view == PW_VIEW_PREVIEW) {
        if (ascii == '\r' || ascii == 'p' || ascii == 'P') {
            pw_ed.view = PW_VIEW_EDITOR;
            ovl_print_run();
        } else if (ascii == 's' || ascii == 'S') {
            pw_prn.preview_sheet ^= 1;
        }
        return;
    }
    if (pw_ed.view == PW_VIEW_PRINT) {
        if (ascii == '\r') {
            pw_ed.view = PW_VIEW_EDITOR;
            ovl_print_run();
        } else if (ascii == '\t') {
            pw_prn.dest = (pw_prn.dest + 1) % 5;
        }
        return;
    }
    if (pw_ed.view == PW_VIEW_HELP) {
        if (ascii == ' ' || ascii == '\r') pw_ed.help_page ^= 1;
        return;
    }
    if (ascii == '\r')
        pw_ed.view = PW_VIEW_EDITOR;
}

/* ---- Central Menu Command Dispatcher (for BOTH in-window & native menus) - */
static void ovl_menu_exec(int menu, int item)
{
    struct pw_obj *o;
    o = (pw_ed.sel_primary >= 0) ? &pw_doc.obj[pw_ed.sel_primary] : 0;

    if (menu == 0) { /* File */
        if (item == 0) pw_ed.view = PW_VIEW_CHOOSER;
        else if (item == 1) {
            pw_ed.fdlg_purpose = 0;
            os88_file_dlg(OS88_FDLG_OPEN, pw_ed.win, "BIRTHDAY.PWX");
        } else if (item == 2) {
            if (pw_ed.has_file && pw_ed.filename[0]) ovl_pwx_save(pw_ed.filename, 0);
            else {
                pw_ed.fdlg_purpose = 1;
                os88_file_dlg(OS88_FDLG_SAVE, pw_ed.win,
                              pw_ed.filename[0] ? pw_ed.filename : "UNTITLED.PWX");
            }
        } else if (item == 3) {
            pw_ed.fdlg_purpose = 1;
            os88_file_dlg(OS88_FDLG_SAVE, pw_ed.win,
                          pw_ed.filename[0] ? pw_ed.filename : "UNTITLED.PWX");
        } else if (item == 4) {
            pw_ed.fdlg_purpose = 3;
            os88_file_dlg(OS88_FDLG_SAVE, pw_ed.win, "COLLECT.PWX");
        } else if (item == 5) {
            pw_ed.fdlg_purpose = 2;
            os88_file_dlg(OS88_FDLG_OPEN, pw_ed.win, "STAR.SVG");
        } else if (item == 6) pw_ed.view = PW_VIEW_PAGESET;
        else if (item == 7) os88_wm_close(pw_ed.win);
    } else if (menu == 1) { /* Edit */
        if (item == 0) { if (!pw_undo_do()) pw_set_status("Nothing to undo"); }
        else if (item == 1) { if (!pw_redo_do()) pw_set_status("Nothing to redo"); }
        else if (item == 2) { ovl_obj_copy_sel(); pw_obj_delete_sel(); }
        else if (item == 3) { ovl_obj_copy_sel(); pw_set_status("Copied"); }
        else if (item == 4) ovl_obj_paste(18);
        else if (item == 5) pw_obj_duplicate_sel();
        else if (item == 6) pw_obj_delete_sel();
    } else if (menu == 2) { /* Project */
        if (item == 0) pw_ed.view = PW_VIEW_CHOOSER;
        else if (item == 1) pw_ed.view = PW_VIEW_CALSET;
        else if (item == 2) pw_ed.view = PW_VIEW_LBLSET;
        else if (item == 3) pw_ed.view = PW_VIEW_BANSET;
        else if (item == 4) pw_ed.view = PW_VIEW_ENVSET;
        else if (item == 5) { pw_undo_push(); pw_doc.fold_mode = (pw_doc.fold_mode + 1) % 3; }
    } else if (menu == 3) { /* Text */
        if (item == 0) {
            if (o && o->type == PW_OBJ_TEXT) {
                pw_ed.txt_cursor = (int)o->txt_len;
                pw_ed.view = PW_VIEW_TEXTEDIT;
            }
        } else if (o && o->type == PW_OBJ_TEXT) {
            pw_undo_push();
            if (item == 1) o->font = (o->font + 1) % PW_FONT_COUNT;
            else if (item == 2) { if (o->size_pt <= 90) o->size_pt += 4; }
            else if (item == 3) { if (o->size_pt >= 12) o->size_pt -= 4; }
            else if (item == 4) o->style ^= PW_TS_BOLD;
            else if (item == 5) o->style ^= PW_TS_ITALIC;
            else if (item == 6) o->style ^= (PW_TS_OUTLINE | PW_TS_SHADOW);
            pw_update_title();
        }
    } else if (menu == 4) { /* Graphics */
        if (item == 0) pw_ed.view = PW_VIEW_ARTPICK;
        else if (item == 1) pw_ed.view = PW_VIEW_BORDER;
        else if (item == 5) pw_ed.view = PW_VIEW_OBJPROP;
        else if (o) {
            pw_undo_push();
            if (item == 2) o->flags ^= PW_OF_FLIPH;
            else if (item == 3) o->flags ^= PW_OF_FLIPV;
            else if (item == 4) o->rot = (o->rot + 1) & 3;
            pw_update_title();
        }
    } else if (menu == 5) { /* Layout */
        if (item == 0) ovl_obj_order(1);
        else if (item == 1) ovl_obj_order(0);
        else if (item == 2) ovl_obj_group(1);
        else if (item == 3) ovl_obj_group(0);
        else if (item == 4) ovl_obj_align(1);
        else if (item == 5) ovl_obj_align(4);
        else if (item == 6) pw_ed.grid_snap = pw_ed.grid_snap ? 0 : 18;
        else if (item == 7) pw_ed.show_margins ^= 1;
    } else if (menu == 6) { /* Print */
        if (item == 0) pw_ed.view = PW_VIEW_PREVIEW;
        else if (item == 1) pw_ed.view = PW_VIEW_PRINT;
        else if (item == 2) { pw_prn.dest = PW_PRN_FILE_ESCP; os88_strcpy(pw_prn.out_name, "PRINT.PRN", 13); ovl_print_run(); }
        else if (item == 3) { pw_prn.dest = PW_PRN_FILE_PBM; os88_strcpy(pw_prn.out_name, "PRINT.PBM", 13); ovl_print_run(); }
        else if (item == 4) { pw_prn.dest = PW_PRN_LPT1; ovl_print_run(); }
    } else if (menu == 7) { /* Help */
        if (item == 0) { pw_ed.help_page = 0; pw_ed.view = PW_VIEW_HELP; }
        else if (item == 1) { pw_ed.help_page = 1; pw_ed.view = PW_VIEW_HELP; }
        else if (item == 2) os88_about(pw_ed.win);
    }
}
