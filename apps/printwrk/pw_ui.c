/* pw_ui.c - 4-adapter workspace layout (VGA/EGA/Hercules/CGA), retro 3D chrome,
 * in-window menu bar & popups, toolbar, toolbox, rulers, Art/Text/Page inspector,
 * page tabs, 16-color palette, status line, and canvas mouse/keyboard editing
 * (PWX-02, PWX-03, PWX-04, PWX-18).
 * #included by printwrk.c.
 */

/* PrintWorks XT 3D theme role table (color & mono) */
static const unsigned char pw_roles_col[GK_ROLES] = {
    0,  /* OUTLINE: black */
    7,  /* FACE: light gray */
    15, /* LIGHT: white */
    8,  /* SHADE: dark gray */
    15, /* FIELD: white */
    0,  /* TEXT: black */
    1,  /* TITLE: navy blue */
    9,  /* TITLELT: light blue */
    15, /* TITLETX: white */
    1,  /* FOCUS: navy blue */
    15, /* FOCUSTX: white */
    14, /* HILITE: yellow */
    0,  /* HILITETX: black */
    8,  /* DISABLED: dark gray */
    0,  /* DROP: black */
    15  /* KEY: white */
};

/* ---- Menu definitions (8 menus on VGA/EGA/Herc; 6 compact on CGA) ------- */
#define PW_INMENU_COUNT 8

static const char *pw_m_titles[PW_INMENU_COUNT] = {
    "File", "Edit", "Project", "Text", "Graphics", "Layout", "Print", "Help"
};
static const char *pw_m_titles_cga[6] = {
    "File", "Edit", "Text", "Art", "Layout", "Print"
};

static const char *pw_mi_file[8] = {
    "New Project...   Ctrl+N",
    "Open...          Ctrl+O",
    "Save             F2",
    "Save As...",
    "Collect Project...",
    "Import Graphic...",
    "Page Setup...",
    "Exit"
};
static const char *pw_mi_edit[7] = {
    "Undo             Ctrl+Z",
    "Redo             Ctrl+Y",
    "Cut              Ctrl+X",
    "Copy             Ctrl+C",
    "Paste            Ctrl+V",
    "Duplicate        Ctrl+D",
    "Delete           Del"
};
static const char *pw_mi_proj[6] = {
    "Project Chooser...",
    "Calendar Setup...",
    "Label Setup...",
    "Banner/Poster Setup...",
    "Envelope Setup...",
    "Card Fold Mode"
};
static const char *pw_mi_text[7] = {
    "Edit Selected Text...",
    "Next Font",
    "Larger (+4 pt)",
    "Smaller (-4 pt)",
    "Toggle Bold",
    "Toggle Italic",
    "Toggle Outline/Shadow"
};
static const char *pw_mi_gfx[6] = {
    "Insert Clipart...  F3",
    "Page Border...",
    "Flip Horizontal",
    "Flip Vertical",
    "Rotate 90 deg",
    "Object Properties..."
};
static const char *pw_mi_lay[8] = {
    "Bring to Front",
    "Send to Back",
    "Group Selected",
    "Ungroup",
    "Align Center H",
    "Align Middle V",
    "Toggle Grid Snap",
    "Toggle Margin Guide"
};
static const char *pw_mi_prn[5] = {
    "Print Preview...   F5",
    "Print Setup...     F9",
    "Print to ESC/P (.PRN)",
    "Export PBM (.PBM)",
    "Print to LPT1"
};
static const char *pw_mi_help[3] = {
    "Quick Start & Keys F1",
    "Folding & Printing",
    "About PrintWorks XT"
};

static int ovl_menu_nitems(int m)
{
    static const unsigned char cnt[8] = { 8, 7, 6, 7, 6, 8, 5, 3 };
    if (m < 0 || m >= 8) return 0;
    return (int)cnt[m];
}

static const char *ovl_menu_item_str(int m, int it)
{
    if (m == 0) return pw_mi_file[it];
    if (m == 1) return pw_mi_edit[it];
    if (m == 2) return pw_mi_proj[it];
    if (m == 3) return pw_mi_text[it];
    if (m == 4) return pw_mi_gfx[it];
    if (m == 5) return pw_mi_lay[it];
    if (m == 6) return pw_mi_prn[it];
    return pw_mi_help[it];
}

/* ---- Adapter profile & responsive geometry (PWX-02, PWX-18) ------------- */

static void ovl_compute_layout(int cw, int ch, int vid_kind, int bpp)
{
    pw_lay.win_w = cw;
    pw_lay.win_h = ch;
    pw_lay.bpp = bpp;

    if (vid_kind == OS88_VID_CGA || ch <= 190) {
        pw_lay.prof = PW_PROF_CGA;
        pw_lay.asp_num = 5;  pw_lay.asp_den = 12;
    } else if (vid_kind == OS88_VID_HERC || (bpp < 4 && cw >= 660)) {
        pw_lay.prof = PW_PROF_HERC;
        pw_lay.asp_num = 29; pw_lay.asp_den = 45;
    } else if (vid_kind == OS88_VID_EGA || ch <= 340) {
        pw_lay.prof = PW_PROF_EGA;
        pw_lay.asp_num = 35; pw_lay.asp_den = 48;
    } else {
        pw_lay.prof = PW_PROF_VGA;
        pw_lay.asp_num = 1;  pw_lay.asp_den = 1;
    }

    if (pw_lay.prof == PW_PROF_CGA) {
        /* Ultra-compact CGA 640x200 workspace matching display-mode-concepts.png */
        pw_lay.mbar_y = 0;  pw_lay.mbar_h = 12;
        pw_lay.tbar_y = 12; pw_lay.tbar_h = 18;
        pw_lay.sbar_h = 12; pw_lay.sbar_y = ch - 12;
        pw_lay.bbar_h = 26; pw_lay.bbar_y = pw_lay.sbar_y - 26;
        pw_lay.lbar_x = 0;  pw_lay.lbar_w = 28;
        pw_lay.rbar_w = 0;  pw_lay.rbar_x = cw; /* Inspector via modal/tab buttons */
        pw_lay.rul_sz = 10;
        pw_lay.clip_cols = 4; pw_lay.clip_rows = 2;
    } else if (pw_lay.prof == PW_PROF_EGA || pw_lay.prof == PW_PROF_HERC) {
        /* Reflowed EGA 640x350 / Hercules 720x348 workspace */
        pw_lay.mbar_y = 0;  pw_lay.mbar_h = 14;
        pw_lay.tbar_y = 14; pw_lay.tbar_h = 22;
        pw_lay.sbar_h = 14; pw_lay.sbar_y = ch - 14;
        pw_lay.bbar_h = 20; pw_lay.bbar_y = pw_lay.sbar_y - 20;
        pw_lay.lbar_x = 0;  pw_lay.lbar_w = 34;
        pw_lay.rbar_w = (pw_lay.prof == PW_PROF_HERC) ? 184 : 162;
        pw_lay.rbar_x = cw - pw_lay.rbar_w;
        pw_lay.rul_sz = 13;
        pw_lay.clip_cols = 2; pw_lay.clip_rows = 3;
    } else {
        /* Full VGA 640x480 workspace matching reference/main-vga.png! */
        pw_lay.mbar_y = 0;  pw_lay.mbar_h = 15;
        pw_lay.tbar_y = 15; pw_lay.tbar_h = 24;
        pw_lay.sbar_h = 15; pw_lay.sbar_y = ch - 15;
        pw_lay.bbar_h = 22; pw_lay.bbar_y = pw_lay.sbar_y - 22;
        pw_lay.lbar_x = 0;  pw_lay.lbar_w = 38;
        pw_lay.rbar_w = 172;
        pw_lay.rbar_x = cw - pw_lay.rbar_w;
        pw_lay.rul_sz = 14;
        pw_lay.clip_cols = 2; pw_lay.clip_rows = 4;
    }

    pw_lay.can_x = pw_lay.lbar_w + 4;
    pw_lay.can_y = pw_lay.tbar_y + pw_lay.tbar_h + 3;
    pw_lay.can_w = pw_lay.rbar_x - pw_lay.can_x - (pw_lay.rbar_w > 0 ? 4 : 2);
    pw_lay.can_h = pw_lay.bbar_y - pw_lay.can_y - 3;
    if (pw_lay.can_w < 64) pw_lay.can_w = 64;
    if (pw_lay.can_h < 40) pw_lay.can_h = 40;
}

/* ---- Drawing helpers for workspace chrome ------------------------------- */

static int pw_ui_font(void)
{
    if (pw_lay.prof == PW_PROF_CGA) return PW_F_DLG08;
    return PW_F_DLG10;
}

static void ovl_draw_icon_btn(int x, int y, int w, int h, int ic_id, int active, int disabled)
{
    int face, st;
    if (active) {
        face = (pw_lay.bpp >= 4) ? 1 : 0; /* navy on color, black on mono */
        st = GK_SUNKEN2;
    } else {
        face = gk_role(GK_R_FACE);
        st = GK_RAISED;
    }
    gk_box(x, y, w, h, st, face);
    if (ic_id >= 0) {
        int id;
        id = (pw_lay.bpp < 4) ? (ic_id - PW_IC_BASE + PW_IC_MBASE) : ic_id;
        bx_spr(x + (w - 16) / 2, y + (h - 14) / 2, id);
    }
    if (disabled) {
        /* Subtle 1-in-4 dither over disabled icon so glyph stays legible */
        bx_dither(x + 2, y + 2, x + w - 3, y + h - 3, gk_role(GK_R_FACE), gk_role(GK_R_SHADE), 2);
        if (ic_id >= 0) {
            int id;
            id = (pw_lay.bpp < 4) ? (ic_id - PW_IC_BASE + PW_IC_MBASE) : ic_id;
            bx_spr(x + (w - 16) / 2, y + (h - 14) / 2, id);
        }
    }
}

static void ovl_draw_menubar(int ox, int oy)
{
    int n, i, x, w, y, h, f;
    y = oy + pw_lay.mbar_y;
    h = pw_lay.mbar_h;
    f = pw_ui_font();
    bx_fill(ox, y, ox + pw_lay.win_w - 1, y + h - 1, gk_role(GK_R_FACE));
    gk_hline(ox, y + h - 1, pw_lay.win_w, 0);

    n = (pw_lay.prof == PW_PROF_CGA) ? 6 : PW_INMENU_COUNT;
    x = ox + 4;
    for (i = 0; i < n; i++) {
        const char *t;
        int col, bg;
        t = (pw_lay.prof == PW_PROF_CGA) ? pw_m_titles_cga[i] : pw_m_titles[i];
        w = bx_twidth(t, f) + 12;
        if (pw_ed.open_menu == i) {
            bg = (pw_lay.bpp >= 4) ? 1 : 0;
            col = 15;
            bx_fill(x, y + 1, x + w - 1, y + h - 2, bg);
        } else {
            col = 0;
        }
        gk_textbox(x, y, w, h - 1, t, col, f, GK_CENTRE);
        x += w + 2;
    }
}

static void ovl_draw_toolbar(int ox, int oy)
{
    static const unsigned char tb_icons[11] = {
        PW_IC_NEW, PW_IC_OPEN, PW_IC_SAVE, PW_IC_UNDO,
        PW_IC_CUT, PW_IC_COPY, PW_IC_PASTE,
        PW_IC_TEXT, PW_IC_ART, PW_IC_BORDER, PW_IC_PRINT
    };
    int i, x, y, bw, bh, sep;
    y = oy + pw_lay.tbar_y;
    bh = pw_lay.tbar_h - 3;
    bw = (pw_lay.prof == PW_PROF_CGA) ? 24 : 28;
    bx_fill(ox, y, ox + pw_lay.win_w - 1, y + pw_lay.tbar_h - 1, gk_role(GK_R_FACE));
    gk_hline(ox, y + pw_lay.tbar_h - 1, pw_lay.win_w, 0);

    x = ox + 4;
    for (i = 0; i < 11; i++) {
        int dis;
        dis = 0;
        if (i == 3 && pw_undo_count <= 0) dis = 1;
        if ((i == 4 || i == 5) && pw_sel_count() == 0) dis = 1;
        ovl_draw_icon_btn(x, y + 1, bw, bh, (int)tb_icons[i], 0, dis);
        x += bw + 2;
        sep = (i == 2 || i == 3 || i == 6 || i == 9);
        if (sep) {
            gk_vline(x + 1, y + 2, bh - 2, 0);
            x += 6;
        }
    }
}

static void ovl_draw_toolbox(int ox, int oy)
{
    static const unsigned char tool_ic[PW_TOOL_COUNT] = {
        PW_IC_SELECT, PW_IC_TEXT, PW_IC_ART, PW_IC_LINE,
        PW_IC_RECT, PW_IC_ELLIPSE, PW_IC_FILL, PW_IC_ZOOM
    };
    int i, x, y, bw, bh, step, max_y;
    x = ox + pw_lay.lbar_x + 2;
    y = oy + pw_lay.tbar_y + pw_lay.tbar_h + 3;
    bw = pw_lay.lbar_w - 4;
    max_y = oy + pw_lay.bbar_y - 4;
    step = (max_y - y) / PW_TOOL_COUNT;
    if (step > 34) step = 34;
    if (step < 14) step = 14;
    bh = step - 2;
    if (bh < 13) bh = 13;

    gk_box(ox + pw_lay.lbar_x, oy + pw_lay.tbar_y + pw_lay.tbar_h,
           pw_lay.lbar_w, pw_lay.bbar_y - (pw_lay.tbar_y + pw_lay.tbar_h),
           GK_RAISED, gk_role(GK_R_FACE));

    for (i = 0; i < PW_TOOL_COUNT; i++) {
        ovl_draw_icon_btn(x, y + i * step, bw, bh, (int)tool_ic[i], pw_ed.tool == i, 0);
    }
}

static void ovl_draw_rulers(int ox, int oy)
{
    static char num[6];
    int cx, cy, cw, ch, rs, inch, px, py, f;
    cx = ox + pw_lay.can_x;
    cy = oy + pw_lay.can_y;
    cw = pw_lay.can_w;
    ch = pw_lay.can_h;
    rs = pw_lay.rul_sz;
    f = PW_F_DLG08;

    /* Corner box + horizontal ruler + vertical ruler */
    gk_box(cx, cy, rs, rs, GK_FLAT, gk_role(GK_R_FACE));
    bx_fill(cx + rs, cy, cx + cw - 1, cy + rs - 1, 15);
    bx_fill(cx, cy + rs, cx + rs - 1, cy + ch - 1, 15);
    bx_fill(cx + rs, cy + rs - 1, cx + cw - 1, cy + rs - 1, 0);
    bx_fill(cx + rs - 1, cy + rs, cx + rs - 1, cy + ch - 1, 0);

    /* Horizontal inch ticks */
    for (inch = 0; inch <= 16; inch++) {
        px = pw_tx(inch * 72);
        if (px >= cx + rs && px < cx + cw - 4) {
            bx_fill(px, cy + rs - 5, px, cy + rs - 1, 0);
            os88_utoa((unsigned)inch, num);
            bx_text(px + 2, cy + 1, num, 0, f);
        }
        /* Half-inch tick */
        px = pw_tx(inch * 72 + 36);
        if (px >= cx + rs && px < cx + cw - 2)
            bx_fill(px, cy + rs - 3, px, cy + rs - 1, 0);
    }

    /* Vertical inch ticks */
    for (inch = 0; inch <= 14; inch++) {
        py = pw_ty(inch * 72);
        if (py >= cy + rs && py < cy + ch - 4) {
            bx_fill(cx + rs - 5, py, cx + rs - 1, py, 0);
            os88_utoa((unsigned)inch, num);
            bx_text(cx + 1, py + 1, num, 0, f);
        }
        py = pw_ty(inch * 72 + 36);
        if (py >= cy + rs && py < cy + ch - 2)
            bx_fill(cx + rs - 3, py, cx + rs - 1, py, 0);
    }
}

static void ovl_draw_inspector(int ox, int oy)
{
    static char tmp[24];
    int rx, ry, rw, rh, tab_w, f, y, i;
    if (pw_lay.rbar_w <= 0)
        return;

    rx = ox + pw_lay.rbar_x;
    ry = oy + pw_lay.tbar_y + pw_lay.tbar_h + 2;
    rw = pw_lay.rbar_w - 2;
    rh = pw_lay.bbar_y - (pw_lay.tbar_y + pw_lay.tbar_h) - 4;
    f = pw_ui_font();

    /* Tabs: Art | Text | Page */
    tab_w = rw / 3;
    gk_tab(rx, ry, tab_w, 18, "Art", f, pw_ed.insp_tab == PW_INSP_ART);
    gk_tab(rx + tab_w, ry, tab_w, 18, "Text", f, pw_ed.insp_tab == PW_INSP_TEXT);
    gk_tab(rx + tab_w * 2, ry, rw - tab_w * 2, 18, "Page", f, pw_ed.insp_tab == PW_INSP_PAGE);

    /* Main inspector panel body */
    gk_box(rx, ry + 17, rw, rh - 17, GK_RAISED, gk_role(GK_R_FACE));
    y = ry + 22;

    if (pw_ed.insp_tab == PW_INSP_ART) {
        int cols, rows, cell_w, cell_h, per_page, base_id, r, c;
        /* Category dropdown */
        gk_drop(rx + 6, y, rw - 12, 18, pw_cat_names[pw_ed.art_cat], f);
        y += 22;
        cols = pw_lay.clip_cols;
        rows = pw_lay.clip_rows;
        per_page = cols * rows;
        cell_w = (rw - 12) / cols;
        cell_h = (pw_lay.prof == PW_PROF_VGA) ? 34 : 36;
        if (pw_lay.prof != PW_PROF_VGA && y + rows * cell_h + 24 > ry + rh)
            cell_h = (ry + rh - y - 24) / rows;
        if (cell_h < 24) cell_h = 24;

        pw_ensure_thumb();
        base_id = pw_ed.art_cat * 8 + pw_ed.art_page * per_page;
        for (r = 0; r < rows; r++) {
            for (c = 0; c < cols; c++) {
                int idx, cx, cy, tid;
                idx = base_id + r * cols + c;
                cx = rx + 6 + c * cell_w;
                cy = y + r * cell_h;
                gk_box(cx, cy, cell_w, cell_h, GK_SUNKEN, 15);
                if (idx < pw_ed.art_cat * 8 + 8) {
                    tid = (pw_lay.bpp < 4 ? PW_TH_MBASE : PW_TH_BASE) + idx;
                    bx_spr(cx + (cell_w - 24) / 2, cy + (cell_h - 20) / 2, tid);
                }
            }
        }
        y += rows * cell_h + 4;

        /* On EGA/Hercules (6 per page), show < / > pager buttons */
        if (per_page < 8) {
            gk_button(rx + 6, y, (rw - 16) / 2, 18, "< Prev", f, GK_B_FLAT);
            gk_button(rx + 10 + (rw - 16) / 2, y, (rw - 16) / 2, 18, "Next >", f, GK_B_FLAT);
        } else if (ry + rh - y >= 112) {
            /* VGA: Text style mini-section matching reference/main-vga.png! */
            int fn, sz, al, k;
            struct pw_obj *so;
            so = (pw_ed.sel_primary >= 0) ? &pw_doc.obj[pw_ed.sel_primary] : 0;
            fn = (so && so->type == PW_OBJ_TEXT) ? (int)so->font : 0;
            sz = (so && so->type == PW_OBJ_TEXT) ? (int)so->size_pt : 36;
            al = (so && so->type == PW_OBJ_TEXT) ? (int)so->align : PW_AL_CENTER;

            gk_box(rx + 6, y, rw - 12, ry + rh - y - 4, GK_ETCHED, -1);
            bx_fill(rx + 12, y - 4, rx + 78, y + 6, gk_role(GK_R_FACE));
            bx_text(rx + 14, y - 4, "Text style", 0, f);
            y += 10;
            bx_text(rx + 10, y + 3, "Font:", 0, f);
            gk_drop(rx + 46, y, rw - 56, 17, pw_font_names[fn], f);
            y += 20;
            bx_text(rx + 10, y + 3, "Size:", 0, f);
            os88_utoa((unsigned)sz, tmp);
            os88_strcpy(tmp + os88_strlen(tmp), " pt", 8);
            gk_drop(rx + 46, y, rw - 56, 17, tmp, f);
            y += 21;
            /* Left / Center / Right alignment buttons */
            gk_button(rx + 18, y, 38, 18, "L", f, (al == 0 ? GK_B_FOCUS : GK_B_NORMAL) | GK_B_FLAT);
            gk_button(rx + 60, y, 38, 18, "C", f, (al == 1 ? GK_B_FOCUS : GK_B_NORMAL) | GK_B_FLAT);
            gk_button(rx + 102, y, 38, 18, "R", f, (al == 2 ? GK_B_FOCUS : GK_B_NORMAL) | GK_B_FLAT);
            y += 22;
            /* 2x8 swatch palette */
            for (k = 0; k < 16; k++) {
                int sx, sy, sw;
                sw = (rw - 24) / 8;
                sx = rx + 12 + (k & 7) * sw;
                sy = y + (k >> 3) * 13;
                bx_fill(sx, sy, sx + sw - 2, sy + 11, k);
                gk_box(sx, sy, sw - 1, 12, (pw_ed.fg_col == k) ? GK_SUNKEN2 : GK_FLAT, -1);
            }
        }
    } else if (pw_ed.insp_tab == PW_INSP_TEXT) {
        struct pw_obj *so;
        int fn, sz, st, al;
        so = (pw_ed.sel_primary >= 0 && pw_doc.obj[pw_ed.sel_primary].type == PW_OBJ_TEXT)
             ? &pw_doc.obj[pw_ed.sel_primary] : 0;
        fn = so ? (int)so->font : 0;
        sz = so ? (int)so->size_pt : 24;
        st = so ? (int)so->style : 0;
        al = so ? (int)so->align : PW_AL_CENTER;

        bx_text(rx + 8, y, "Font Family:", 0, f); y += 13;
        gk_drop(rx + 8, y, rw - 16, 18, pw_font_names[fn], f); y += 22;
        bx_text(rx + 8, y, "Point Size:", 0, f); y += 13;
        os88_utoa((unsigned)sz, tmp);
        os88_strcpy(tmp + os88_strlen(tmp), " pt", 8);
        gk_button(rx + 8, y, 28, 18, "-", f, GK_B_FLAT);
        gk_box(rx + 38, y, rw - 76, 18, GK_SUNKEN, 15);
        gk_textbox(rx + 38, y, rw - 76, 18, tmp, 0, f, GK_CENTRE);
        gk_button(rx + rw - 36, y, 28, 18, "+", f, GK_B_FLAT);
        y += 24;

        gk_button(rx + 8, y, (rw - 20) / 2, 18, "Bold", f, ((st & PW_TS_BOLD) ? GK_B_FOCUS : 0) | GK_B_FLAT);
        gk_button(rx + 12 + (rw - 20) / 2, y, (rw - 20) / 2, 18, "Italic", f, ((st & PW_TS_ITALIC) ? GK_B_FOCUS : 0) | GK_B_FLAT);
        y += 22;
        gk_button(rx + 8, y, (rw - 20) / 2, 18, "Outline", f, ((st & PW_TS_OUTLINE) ? GK_B_FOCUS : 0) | GK_B_FLAT);
        gk_button(rx + 12 + (rw - 20) / 2, y, (rw - 20) / 2, 18, "Shadow", f, ((st & PW_TS_SHADOW) ? GK_B_FOCUS : 0) | GK_B_FLAT);
        y += 24;
        gk_button(rx + 8, y, 42, 18, "Left", f, (al == 0 ? GK_B_FOCUS : 0) | GK_B_FLAT);
        gk_button(rx + 54, y, 48, 18, "Center", f, (al == 1 ? GK_B_FOCUS : 0) | GK_B_FLAT);
        gk_button(rx + 106, y, 44, 18, "Right", f, (al == 2 ? GK_B_FOCUS : 0) | GK_B_FLAT);
        y += 24;
        gk_button(rx + 8, y, rw - 16, 20, "Edit Text...", f, GK_B_FLAT);
    } else {
        /* PW_INSP_PAGE */
        bx_text(rx + 8, y, "Page Border:", 0, f); y += 13;
        gk_drop(rx + 8, y, rw - 16, 18, pw_bdr_names[pw_doc.pg[pw_ed.cur_page].border_id], f);
        y += 24;
        bx_text(rx + 8, y, "Zoom:", 0, f); y += 13;
        gk_button(rx + 8, y, 36, 18, "25%", f, (pw_ed.zoom_pct == 25 ? GK_B_FOCUS : 0) | GK_B_FLAT);
        gk_button(rx + 46, y, 36, 18, "50%", f, (pw_ed.zoom_pct == 50 ? GK_B_FOCUS : 0) | GK_B_FLAT);
        gk_button(rx + 84, y, 36, 18, "75%", f, (pw_ed.zoom_pct == 75 ? GK_B_FOCUS : 0) | GK_B_FLAT);
        gk_button(rx + 122, y, 38, 18, "100%", f, (pw_ed.zoom_pct == 100 ? GK_B_FOCUS : 0) | GK_B_FLAT);
        y += 24;
        gk_check(rx + 8, y, 12, pw_ed.show_margins, 0);
        bx_text(rx + 24, y + 1, "Show Margins", 0, f); y += 18;
        gk_check(rx + 8, y, 12, pw_ed.grid_snap > 0, 0);
        bx_text(rx + 24, y + 1, "Snap to Grid", 0, f); y += 22;
        gk_button(rx + 8, y, rw - 16, 19, "Page Setup...", f, GK_B_FLAT); y += 22;
        gk_button(rx + 8, y, rw - 16, 19, "Print Preview", f, GK_B_FLAT);
    }
    (void)i;
}

static void ovl_draw_bottombar(int ox, int oy)
{
    int y, h, f, x, k;
    y = oy + pw_lay.bbar_y;
    h = pw_lay.bbar_h;
    f = pw_ui_font();
    bx_fill(ox, y, ox + pw_lay.win_w - 1, y + h - 1, gk_role(GK_R_FACE));
    gk_hline(ox, y, pw_lay.win_w, 1);

    if (pw_lay.prof == PW_PROF_CGA) {
        /* CGA compact bar matching display-mode-concepts.png: Font, Border, Text/Art/Preview/Print */
        struct pw_obj *so;
        int fn;
        so = (pw_ed.sel_primary >= 0 && pw_doc.obj[pw_ed.sel_primary].type == PW_OBJ_TEXT)
             ? &pw_doc.obj[pw_ed.sel_primary] : 0;
        fn = so ? (int)so->font : 0;
        bx_text(ox + 6, y + 4, "Font:", 0, f);
        gk_drop(ox + 38, y + 2, 74, 11, pw_font_names[fn], f);
        bx_text(ox + 6, y + 15, "Bdr:", 0, f);
        gk_drop(ox + 38, y + 14, 74, 11, pw_bdr_names[pw_doc.pg[pw_ed.cur_page].border_id], f);
        gk_button(ox + 122, y + 2, 54, 11, "Page", f, GK_B_FLAT);
        gk_button(ox + 122, y + 14, 54, 11, "Props", f, GK_B_FLAT);
        gk_button(ox + 184, y + 2, 62, 11, "Text", f, GK_B_FLAT);
        gk_button(ox + 252, y + 2, 62, 11, "Art", f, GK_B_FLAT);
        gk_button(ox + 184, y + 14, 62, 11, "Preview", f, GK_B_FLAT);
        gk_button(ox + 252, y + 14, 62, 11, "Print", f, GK_B_FLAT);
        /* Also show Front/Inside/Back on cards */
        if (pw_doc.proj_type == PW_PROJ_CARD) {
            gk_button(ox + 324, y + 2, 52, 22, "Front", f, (pw_ed.cur_page == 0 ? GK_B_FOCUS : 0) | GK_B_FLAT);
            gk_button(ox + 378, y + 2, 56, 22, "Inside", f, ((pw_ed.cur_page == 1 || pw_ed.cur_page == 2) ? GK_B_FOCUS : 0) | GK_B_FLAT);
            gk_button(ox + 436, y + 2, 52, 22, "Back", f, (pw_ed.cur_page == 3 ? GK_B_FOCUS : 0) | GK_B_FLAT);
        }
        return;
    }

    /* Page tabs (Front | Inside | Back for Greeting Card, or Page 1..N) */
    x = ox + 6;
    if (pw_doc.proj_type == PW_PROJ_CARD) {
        gk_button(x, y + 2, 54, h - 4, "Front", f, (pw_ed.cur_page == 0 ? GK_B_FOCUS : 0) | GK_B_FLAT); x += 56;
        gk_button(x, y + 2, 58, h - 4, "Inside L", f, (pw_ed.cur_page == 1 ? GK_B_FOCUS : 0) | GK_B_FLAT); x += 60;
        gk_button(x, y + 2, 58, h - 4, "Inside R", f, (pw_ed.cur_page == 2 ? GK_B_FOCUS : 0) | GK_B_FLAT); x += 60;
        gk_button(x, y + 2, 52, h - 4, "Back", f, (pw_ed.cur_page == 3 ? GK_B_FOCUS : 0) | GK_B_FLAT); x += 56;
    } else {
        static char plbl[12];
        for (k = 0; k < (int)pw_doc.num_pages; k++) {
            os88_strcpy(plbl, "Page ", 12);
            os88_utoa((unsigned)(k + 1), plbl + 5);
            gk_button(x, y + 2, 56, h - 4, plbl, f, (pw_ed.cur_page == k ? GK_B_FOCUS : 0) | GK_B_FLAT);
            x += 58;
        }
    }
    gk_vline(x + 2, y + 3, h - 6, 0);
    x += 8;

    /* 16-color quick palette bar (or pattern bar on mono) */
    if (pw_lay.bpp >= 4) {
        int sw;
        sw = (pw_lay.win_w - (x - ox) - 10) / 16;
        if (sw > 18) sw = 18;
        if (sw < 10) sw = 10;
        for (k = 0; k < 16; k++) {
            bx_fill(x + k * sw, y + 4, x + (k + 1) * sw - 2, y + h - 5, k);
            gk_box(x + k * sw, y + 4, sw - 1, h - 8, (pw_ed.fg_col == k) ? GK_SUNKEN2 : GK_FLAT, -1);
        }
    } else {
        bx_text(x, y + 5, "F5 Preview   F9 Print", 0, f);
    }
}

static void ovl_draw_statusbar(int ox, int oy)
{
    static char left[64];
    static char num[8];
    int y, h, f;
    y = oy + pw_lay.sbar_y;
    h = pw_lay.sbar_h;
    f = PW_F_DLG08;
    bx_fill(ox, y, ox + pw_lay.win_w - 1, y + h - 1, gk_role(GK_R_FACE));
    gk_hline(ox, y, pw_lay.win_w, 1);

    if (pw_ed.status_msg[0] != 0) {
        os88_strcpy(left, pw_ed.status_msg, 64);
    } else {
        os88_strcpy(left, pw_proj_names[pw_doc.proj_type], 64);
        os88_strcpy(left + os88_strlen(left), " | ", 64 - os88_strlen(left));
        os88_strcpy(left + os88_strlen(left),
                    pw_doc.paper_kind == PW_PAPER_A4 ? "A4 | " : "Letter | ",
                    64 - os88_strlen(left));
        os88_utoa((unsigned)pw_ed.zoom_pct, num);
        os88_strcpy(left + os88_strlen(left), num, 64 - os88_strlen(left));
        os88_strcpy(left + os88_strlen(left), "% | ", 64 - os88_strlen(left));
        os88_strcpy(left + os88_strlen(left),
                    pw_lay.prof == PW_PROF_VGA ? "VGA 640x480" :
                    pw_lay.prof == PW_PROF_EGA ? "EGA 640x350" :
                    pw_lay.prof == PW_PROF_HERC ? "Herc 720x348" : "CGA 640x200",
                    64 - os88_strlen(left));
    }
    bx_text(ox + 6, y + 3, left, 0, f);
    gk_text(ox + pw_lay.win_w - 294, y + 3, 274,
            "F1 Help  F2 Save  F3 Art  F5 Preview  F9 Print", 0, f, GK_RIGHT);
}

static void ovl_draw_menu_popup(int ox, int oy)
{
    int m, n, i, px, py, pw, ph, x, f;
    m = pw_ed.open_menu;
    if (m < 0 || m >= PW_INMENU_COUNT) return;
    f = pw_ui_font();
    n = (pw_lay.prof == PW_PROF_CGA) ? 6 : PW_INMENU_COUNT;
    x = ox + 4;
    for (i = 0; i < m && i < n; i++) {
        const char *t;
        t = (pw_lay.prof == PW_PROF_CGA) ? pw_m_titles_cga[i] : pw_m_titles[i];
        x += bx_twidth(t, f) + 14;
    }
    /* Map compact CGA menu index (0..5) -> logical menu index */
    if (pw_lay.prof == PW_PROF_CGA) {
        static const unsigned char cga_map[6] = { 0, 1, 3, 4, 5, 6 };
        m = (int)cga_map[m];
    }
    n = ovl_menu_nitems(m);
    px = x;
    py = oy + pw_lay.mbar_y + pw_lay.mbar_h;
    pw = 166;
    ph = n * 15 + 6;
    if (px + pw > ox + pw_lay.win_w - 4) px = ox + pw_lay.win_w - pw - 4;
    gk_box(px, py, pw, ph, GK_RAISED | GK_SHADOW, gk_role(GK_R_FACE));
    for (i = 0; i < n; i++) {
        int iy, sel;
        iy = py + 3 + i * 15;
        sel = (pw_ed.menu_hl == i);
        if (sel)
            bx_fill(px + 2, iy, px + pw - 3, iy + 14, (pw_lay.bpp >= 4) ? 1 : 0);
        bx_text(px + 8, iy + 2, ovl_menu_item_str(m, i), sel ? 15 : 0, f);
    }
}

/* Paint the entire window content inside the active draw.inc strip! */
static void ovl_paint_strip(int ox, int oy)
{
    int desk_col;
    /* Classic teal workspace backdrop on VGA/EGA, white/dither on mono */
    desk_col = (pw_lay.bpp >= 4) ? 3 : 15;
    bx_fill(ox, oy, ox + pw_lay.win_w - 1, oy + pw_lay.win_h - 1, desk_col);

    if (pw_ed.view != PW_VIEW_EDITOR) {
        ovl_draw_menubar(ox, oy);
        ovl_paint_modal(ox, oy);
        ovl_draw_statusbar(ox, oy);
        if (pw_ed.open_menu >= 0) ovl_draw_menu_popup(ox, oy);
        return;
    }

    ovl_draw_menubar(ox, oy);
    ovl_draw_toolbar(ox, oy);
    ovl_draw_toolbox(ox, oy);

    /* Canvas well (sunken light-gray mat around paper) */
    gk_box(ox + pw_lay.can_x, oy + pw_lay.can_y, pw_lay.can_w, pw_lay.can_h,
           GK_SUNKEN, (pw_lay.bpp >= 4) ? 7 : 15);
    pw_xform_screen(ox, oy);
    ovl_draw_rulers(ox, oy);
    pw_render_page(pw_ed.cur_page, 1, 1);

    ovl_draw_inspector(ox, oy);
    ovl_draw_bottombar(ox, oy);
    ovl_draw_statusbar(ox, oy);
    if (pw_ed.open_menu >= 0)
        ovl_draw_menu_popup(ox, oy);
}

/* ---- Canvas hit testing & interaction (PWX-03, PWX-04) ------------------ */

static int pw_hit_handle(int mx, int my, int idx)
{
    struct pw_obj *o;
    int x1, y1, x2, y2, mx2, my2, i;
    static int hx[8], hy[8];
    o = &pw_doc.obj[idx];
    x1 = pw_tx(o->x) - 2; y1 = pw_ty(o->y) - 2;
    x2 = pw_tx(o->x + o->w) + 2; y2 = pw_ty(o->y + o->h) + 2;
    mx2 = (x1 + x2) / 2; my2 = (y1 + y2) / 2;
    hx[0] = x1; hy[0] = y1; hx[1] = mx2; hy[1] = y1; hx[2] = x2; hy[2] = y1;
    hx[3] = x2; hy[3] = my2; hx[4] = x2; hy[4] = y2; hx[5] = mx2; hy[5] = y2;
    hx[6] = x1; hy[6] = y2; hx[7] = x1; hy[7] = my2;
    for (i = 0; i < 8; i++) {
        if (mx >= hx[i] - 4 && mx <= hx[i] + 4 && my >= hy[i] - 4 && my <= hy[i] + 4)
            return i;
    }
    return -1;
}

static int pw_hit_object(int mx, int my)
{
    int i;
    for (i = (int)pw_doc.num_objs - 1; i >= 0; i--) {
        struct pw_obj *o;
        int x1, y1, x2, y2;
        o = &pw_doc.obj[i];
        if (o->page != (unsigned char)pw_ed.cur_page || !(o->flags & PW_OF_VISIBLE))
            continue;
        x1 = pw_tx(o->x); y1 = pw_ty(o->y);
        x2 = pw_tx(o->x + o->w); y2 = pw_ty(o->y + o->h);
        if (x1 > x2) { int t = x1; x1 = x2; x2 = t; }
        if (y1 > y2) { int t = y1; y1 = y2; y2 = t; }
        if (mx >= x1 - 3 && mx <= x2 + 3 && my >= y1 - 3 && my <= y2 + 3)
            return i;
    }
    return -1;
}

static void pw_apply_color_to_sel(int col)
{
    int i;
    pw_ed.fg_col = col;
    if (pw_sel_count() == 0) return;
    pw_undo_push();
    for (i = 0; i < (int)pw_doc.num_objs; i++) {
        if (pw_doc.obj[i].page == (unsigned char)pw_ed.cur_page && pw_is_sel(i)) {
            if (pw_doc.obj[i].type == PW_OBJ_CLIP)
                pw_doc.obj[i].tint = (unsigned char)col;
            else if (pw_ed.tool == PW_TOOL_FILL && pw_doc.obj[i].type == PW_OBJ_SHAPE)
                pw_doc.obj[i].bg = (unsigned char)col;
            else
                pw_doc.obj[i].fg = (unsigned char)col;
        }
    }
    pw_update_title();
}

static void pw_insert_clipart(int cid)
{
    int idx;
    pw_undo_push();
    idx = pw_obj_add(PW_OBJ_CLIP, pw_ed.cur_page,
                     (pw_doc.page_w - 144) / 2, (pw_doc.page_h - 144) / 2, 144, 144);
    if (idx >= 0) {
        pw_doc.obj[idx].sub = (unsigned char)cid;
        pw_sel_one(idx);
        pw_ed.tool = PW_TOOL_SELECT;
        pw_set_status("Inserted clipart");
    }
    pw_update_title();
}

static void ovl_handle_click(int ox, int oy, int sx, int sy)
{
    int rx, ry, i, n, x, f;
    rx = sx - ox;
    ry = sy - oy;
    f = pw_ui_font();
    pw_ed.status_msg[0] = 0;

    /* 1. Active menu popup click */
    if (pw_ed.open_menu >= 0) {
        int m, px, py, pw, ph, lm;
        m = pw_ed.open_menu;
        n = (pw_lay.prof == PW_PROF_CGA) ? 6 : PW_INMENU_COUNT;
        x = ox + 4;
        for (i = 0; i < m && i < n; i++) {
            const char *t;
            t = (pw_lay.prof == PW_PROF_CGA) ? pw_m_titles_cga[i] : pw_m_titles[i];
            x += bx_twidth(t, f) + 14;
        }
        lm = m;
        if (pw_lay.prof == PW_PROF_CGA) {
            static const unsigned char cga_map[6] = { 0, 1, 3, 4, 5, 6 };
            lm = (int)cga_map[m];
        }
        n = ovl_menu_nitems(lm);
        px = x; py = oy + pw_lay.mbar_y + pw_lay.mbar_h;
        pw = 166; ph = n * 15 + 6;
        if (px + pw > ox + pw_lay.win_w - 4) px = ox + pw_lay.win_w - pw - 4;
        pw_ed.open_menu = -1;
        if (sx >= px && sx < px + pw && sy >= py + 3 && sy < py + ph - 3) {
            int it;
            it = (sy - (py + 3)) / 15;
            if (it >= 0 && it < n)
                ovl_menu_exec(lm, it);
        }
        pw_repaint(4);
        return;
    }

    /* 2. Menu bar click */
    if (ry >= pw_lay.mbar_y && ry < pw_lay.mbar_y + pw_lay.mbar_h) {
        n = (pw_lay.prof == PW_PROF_CGA) ? 6 : PW_INMENU_COUNT;
        x = 4;
        for (i = 0; i < n; i++) {
            const char *t;
            int w;
            t = (pw_lay.prof == PW_PROF_CGA) ? pw_m_titles_cga[i] : pw_m_titles[i];
            w = bx_twidth(t, f) + 12;
            if (rx >= x && rx < x + w) {
                pw_ed.open_menu = i;
                pw_ed.menu_hl = 0;
                pw_repaint(4);
                return;
            }
            x += w + 2;
        }
        return;
    }

    /* 3. Modal views delegate to pw_dlg.c */
    if (pw_ed.view != PW_VIEW_EDITOR) {
        ovl_click_modal(rx, ry);
        pw_repaint(4);
        return;
    }

    /* 4. Toolbar click */
    if (ry >= pw_lay.tbar_y && ry < pw_lay.tbar_y + pw_lay.tbar_h) {
        int bw, sep;
        bw = (pw_lay.prof == PW_PROF_CGA) ? 24 : 28;
        x = 4;
        for (i = 0; i < 11; i++) {
            if (rx >= x && rx < x + bw) {
                if (i == 0) { pw_ed.view = PW_VIEW_CHOOSER; }
                else if (i == 1) { ovl_menu_exec(0, 1); }
                else if (i == 2) { ovl_menu_exec(0, 2); }
                else if (i == 3) { pw_undo_do(); }
                else if (i == 4) { ovl_obj_copy_sel(); pw_obj_delete_sel(); }
                else if (i == 5) { ovl_obj_copy_sel(); pw_set_status("Copied selection"); }
                else if (i == 6) { ovl_obj_paste(18); }
                else if (i == 7) { pw_ed.tool = PW_TOOL_TEXT; pw_set_status("Text tool: click canvas"); }
                else if (i == 8) { pw_ed.insp_tab = PW_INSP_ART; if (pw_lay.rbar_w == 0) pw_ed.view = PW_VIEW_ARTPICK; }
                else if (i == 9) { pw_ed.view = PW_VIEW_BORDER; }
                else if (i == 10) { pw_ed.view = PW_VIEW_PRINT; }
                pw_repaint(4);
                return;
            }
            x += bw + 2;
            sep = (i == 2 || i == 3 || i == 6 || i == 9);
            if (sep) x += 6;
        }
        return;
    }

    /* 5. Left toolbox click */
    if (rx >= pw_lay.lbar_x && rx < pw_lay.lbar_x + pw_lay.lbar_w &&
        ry >= pw_lay.tbar_y + pw_lay.tbar_h && ry < pw_lay.bbar_y) {
        int y0, step, tid;
        y0 = pw_lay.tbar_y + pw_lay.tbar_h + 3;
        step = (pw_lay.bbar_y - 4 - y0) / PW_TOOL_COUNT;
        if (step > 34) step = 34;
        if (step < 14) step = 14;
        tid = (ry - y0) / step;
        if (tid >= 0 && tid < PW_TOOL_COUNT) {
            pw_ed.tool = tid;
            if (tid == PW_TOOL_ZOOM) {
                pw_ed.zoom_pct = (pw_ed.zoom_pct == 50) ? 75 : (pw_ed.zoom_pct == 75) ? 100 : 50;
                pw_ed.tool = PW_TOOL_SELECT;
            } else if (tid == PW_TOOL_CLIP) {
                pw_ed.insp_tab = PW_INSP_ART;
                if (pw_lay.rbar_w == 0) pw_ed.view = PW_VIEW_ARTPICK;
            }
            pw_repaint(4);
        }
        return;
    }

    /* 6. Right Inspector click */
    if (pw_lay.rbar_w > 0 && rx >= pw_lay.rbar_x && ry >= pw_lay.tbar_y + pw_lay.tbar_h && ry < pw_lay.bbar_y) {
        int ix, iy, iw, tab_w, y;
        ix = pw_lay.rbar_x;
        iy = pw_lay.tbar_y + pw_lay.tbar_h + 2;
        iw = pw_lay.rbar_w - 2;
        tab_w = iw / 3;
        if (ry < iy + 18) {
            int t;
            t = (rx - ix) / tab_w;
            if (t < 0) t = 0; if (t > 2) t = 2;
            pw_ed.insp_tab = t;
            pw_repaint(4);
            return;
        }
        y = iy + 22;
        if (pw_ed.insp_tab == PW_INSP_ART) {
            int cols, rows, cell_w, cell_h, per_page;
            if (ry >= y && ry < y + 18) {
                pw_ed.art_cat = (pw_ed.art_cat + 1) % PW_CAT_COUNT;
                pw_ed.art_page = 0;
                pw_repaint(4);
                return;
            }
            y += 22;
            cols = pw_lay.clip_cols; rows = pw_lay.clip_rows; per_page = cols * rows;
            cell_w = (iw - 12) / cols;
            cell_h = (pw_lay.prof == PW_PROF_VGA) ? 34 : 36;
            if (pw_lay.prof != PW_PROF_VGA && y + rows * cell_h + 24 > pw_lay.bbar_y - 4)
                cell_h = (pw_lay.bbar_y - 4 - y - 24) / rows;
            if (cell_h < 24) cell_h = 24;
            if (ry >= y && ry < y + rows * cell_h && rx >= ix + 6 && rx < ix + 6 + cols * cell_w) {
                int c, r, cid;
                c = (rx - (ix + 6)) / cell_w;
                r = (ry - y) / cell_h;
                cid = pw_ed.art_cat * 8 + pw_ed.art_page * per_page + r * cols + c;
                if (cid < pw_ed.art_cat * 8 + 8)
                    pw_insert_clipart(cid);
                pw_repaint(4);
                return;
            }
            y += rows * cell_h + 4;
            if (per_page < 8 && ry >= y && ry < y + 20) {
                pw_ed.art_page ^= 1;
                pw_repaint(4);
                return;
            }
            /* VGA Text style mini-controls */
            if (per_page == 8) {
                y += 10;
                if (ry >= y && ry < y + 18) { ovl_menu_exec(3, 1); pw_repaint(4); return; }
                y += 20;
                if (ry >= y && ry < y + 18) { ovl_menu_exec(3, 2); pw_repaint(4); return; }
                y += 21;
                if (ry >= y && ry < y + 18 && pw_ed.sel_primary >= 0) {
                    int al;
                    al = (rx < ix + 58) ? 0 : (rx < ix + 100) ? 1 : 2;
                    pw_undo_push();
                    pw_doc.obj[pw_ed.sel_primary].align = (unsigned char)al;
                    pw_repaint(4);
                    return;
                }
                y += 22;
                if (ry >= y && ry < y + 26) {
                    int sw, c, r;
                    sw = (iw - 24) / 8;
                    c = (rx - (ix + 12)) / sw;
                    r = (ry - y) / 13;
                    if (c >= 0 && c < 8 && r >= 0 && r < 2)
                        pw_apply_color_to_sel(r * 8 + c);
                    pw_repaint(4);
                    return;
                }
            }
        } else if (pw_ed.insp_tab == PW_INSP_TEXT) {
            if (ry >= y + 13 && ry < y + 31) ovl_menu_exec(3, 1);
            else if (ry >= y + 48 && ry < y + 66) ovl_menu_exec(3, (rx < ix + iw / 2) ? 3 : 2);
            else if (ry >= y + 72 && ry < y + 90) ovl_menu_exec(3, (rx < ix + iw / 2) ? 4 : 5);
            else if (ry >= y + 94 && ry < y + 112) ovl_menu_exec(3, 6);
            else if (ry >= y + 118 && ry < y + 136 && pw_ed.sel_primary >= 0) {
                int al;
                al = (rx < ix + 52) ? 0 : (rx < ix + 104) ? 1 : 2;
                pw_undo_push();
                pw_doc.obj[pw_ed.sel_primary].align = (unsigned char)al;
            } else if (ry >= y + 142 && ry < y + 164) {
                pw_ed.view = PW_VIEW_TEXTEDIT;
            }
            pw_repaint(4);
            return;
        } else {
            if (ry >= y + 13 && ry < y + 31) pw_ed.view = PW_VIEW_BORDER;
            else if (ry >= y + 50 && ry < y + 68) {
                if (rx < ix + 45) pw_ed.zoom_pct = 25;
                else if (rx < ix + 83) pw_ed.zoom_pct = 50;
                else if (rx < ix + 121) pw_ed.zoom_pct = 75;
                else pw_ed.zoom_pct = 100;
            } else if (ry >= y + 72 && ry < y + 90) pw_ed.show_margins ^= 1;
            else if (ry >= y + 90 && ry < y + 108) pw_ed.grid_snap = pw_ed.grid_snap ? 0 : 18;
            else if (ry >= y + 112 && ry < y + 132) pw_ed.view = PW_VIEW_PAGESET;
            else if (ry >= y + 134 && ry < y + 154) pw_ed.view = PW_VIEW_PREVIEW;
            pw_repaint(4);
            return;
        }
        return;
    }

    /* 7. Bottom bar click (page tabs + palette, or CGA quick buttons) */
    if (ry >= pw_lay.bbar_y && ry < pw_lay.sbar_y) {
        if (pw_lay.prof == PW_PROF_CGA) {
            int row2;
            row2 = (ry >= pw_lay.bbar_y + 13);
            if (rx >= 38 && rx < 112) {
                if (!row2) ovl_menu_exec(3, 1);
                else pw_ed.view = PW_VIEW_BORDER;
            } else if (rx >= 122 && rx < 176) {
                pw_ed.view = row2 ? PW_VIEW_OBJPROP : PW_VIEW_PAGESET;
            } else if (rx >= 184 && rx < 246) {
                pw_ed.view = row2 ? PW_VIEW_PREVIEW : PW_VIEW_TEXTEDIT;
            } else if (rx >= 252 && rx < 314) {
                pw_ed.view = row2 ? PW_VIEW_PRINT : PW_VIEW_ARTPICK;
            } else if (pw_doc.proj_type == PW_PROJ_CARD && rx >= 324) {
                if (rx < 378) pw_ed.cur_page = 0;
                else if (rx < 436) pw_ed.cur_page = (pw_ed.cur_page == 2) ? 1 : 2;
                else pw_ed.cur_page = 3;
                pw_sel_clear();
            }
            pw_repaint(4);
            return;
        }
        if (pw_doc.proj_type == PW_PROJ_CARD && rx >= 6 && rx < 238) {
            if (rx < 62) pw_ed.cur_page = 0;
            else if (rx < 122) pw_ed.cur_page = 1;
            else if (rx < 182) pw_ed.cur_page = 2;
            else pw_ed.cur_page = 3;
            pw_sel_clear();
            pw_repaint(4);
            return;
        }
        if (pw_doc.proj_type != PW_PROJ_CARD && rx >= 6 && rx < 6 + (int)pw_doc.num_pages * 58) {
            pw_ed.cur_page = (rx - 6) / 58;
            pw_sel_clear();
            pw_repaint(4);
            return;
        }
        if (pw_lay.bpp >= 4) {
            int px0, sw, k;
            px0 = (pw_doc.proj_type == PW_PROJ_CARD) ? 246 : (14 + (int)pw_doc.num_pages * 58);
            sw = (pw_lay.win_w - px0 - 10) / 16;
            if (sw > 18) sw = 18; if (sw < 10) sw = 10;
            if (rx >= px0 && rx < px0 + 16 * sw) {
                k = (rx - px0) / sw;
                pw_apply_color_to_sel(k);
                pw_repaint(4);
            }
        }
        return;
    }

    /* 8. Canvas click */
    if (rx >= pw_lay.can_x + pw_lay.rul_sz && rx < pw_lay.can_x + pw_lay.can_w &&
        ry >= pw_lay.can_y + pw_lay.rul_sz && ry < pw_lay.can_y + pw_lay.can_h) {
        int pt_x, pt_y, hit;
        pw_xform_screen(ox, oy);
        pt_x = pw_inv_x(sx);
        pt_y = pw_inv_y(sy);

        if (pw_ed.tool == PW_TOOL_SELECT) {
            if (pw_ed.sel_primary >= 0) {
                int hnd;
                hnd = pw_hit_handle(sx, sy, pw_ed.sel_primary);
                if (hnd >= 0) {
                    pw_ed.drag_mode = 2; /* resize */
                    pw_ed.drag_handle = hnd;
                    pw_ed.drag_x0 = sx; pw_ed.drag_y0 = sy;
                    pw_ed.drag_cx = sx; pw_ed.drag_cy = sy;
                    pw_ed.drag_ox = pw_doc.obj[pw_ed.sel_primary].x;
                    pw_ed.drag_oy = pw_doc.obj[pw_ed.sel_primary].y;
                    pw_ed.drag_ow = pw_doc.obj[pw_ed.sel_primary].w;
                    pw_ed.drag_oh = pw_doc.obj[pw_ed.sel_primary].h;
                    return;
                }
            }
            hit = pw_hit_object(sx, sy);
            if (hit >= 0) {
                if (hit == pw_ed.sel_primary && pw_doc.obj[hit].type == PW_OBJ_TEXT) {
                    /* Clicking already-selected text box activates inline typing */
                    pw_ed.editing_txt = 1;
                    pw_ed.txt_cursor = (int)pw_doc.obj[hit].txt_len;
                    pw_set_status("Typing text (Esc done)");
                } else {
                    pw_sel_one(hit);
                    pw_ed.drag_mode = 1; /* move */
                    pw_ed.drag_x0 = sx; pw_ed.drag_y0 = sy;
                    pw_ed.drag_cx = sx; pw_ed.drag_cy = sy;
                    pw_ed.drag_ox = pw_doc.obj[hit].x;
                    pw_ed.drag_oy = pw_doc.obj[hit].y;
                    pw_ed.drag_ow = pw_doc.obj[hit].w;
                    pw_ed.drag_oh = pw_doc.obj[hit].h;
                }
            } else {
                pw_sel_clear();
            }
            pw_repaint(4);
        } else if (pw_ed.tool == PW_TOOL_TEXT) {
            int idx;
            pw_undo_push();
            idx = pw_obj_add(PW_OBJ_TEXT, pw_ed.cur_page, pt_x, pt_y, 240, 64);
            if (idx >= 0) {
                pw_obj_set_text(idx, "New Text");
                pw_sel_one(idx);
                pw_ed.editing_txt = 1;
                pw_ed.txt_cursor = 8;
                pw_ed.tool = PW_TOOL_SELECT;
                pw_set_status("Type text, Esc to finish");
            }
            pw_update_title();
            pw_repaint(4);
        } else if (pw_ed.tool == PW_TOOL_FILL) {
            hit = pw_hit_object(sx, sy);
            if (hit >= 0) {
                pw_sel_one(hit);
                pw_undo_push();
                if (pw_doc.obj[hit].type == PW_OBJ_SHAPE) {
                    pw_doc.obj[hit].bg = (unsigned char)pw_ed.fg_col;
                    pw_doc.obj[hit].pat = (unsigned char)((pw_doc.obj[hit].pat + 1) & 7);
                } else {
                    pw_doc.obj[hit].fg = (unsigned char)pw_ed.fg_col;
                }
                pw_update_title();
            }
            pw_repaint(4);
        } else if (pw_ed.tool == PW_TOOL_LINE || pw_ed.tool == PW_TOOL_RECT || pw_ed.tool == PW_TOOL_ELLIPSE) {
            pw_ed.drag_mode = 3; /* create shape */
            pw_ed.drag_x0 = sx; pw_ed.drag_y0 = sy;
            pw_ed.drag_cx = sx; pw_ed.drag_cy = sy;
        }
    }
}

static void ovl_handle_mouseup(int ox, int oy, int sx, int sy)
{
    int dx_pt, dy_pt;
    if (pw_ed.drag_mode == 0)
        return;
    pw_xform_screen(ox, oy);
    dx_pt = pw_inv_x(sx) - pw_inv_x(pw_ed.drag_x0);
    dy_pt = pw_inv_y(sy) - pw_inv_y(pw_ed.drag_y0);

    if (pw_ed.drag_mode == 1) {
        if (dx_pt != 0 || dy_pt != 0)
            pw_obj_move_sel(dx_pt, dy_pt);
    } else if (pw_ed.drag_mode == 2 && pw_ed.sel_primary >= 0) {
        int nw, nh;
        nw = pw_ed.drag_ow + dx_pt;
        nh = pw_ed.drag_oh + dy_pt;
        if (nw < 18) nw = 18;
        if (nh < 18) nh = 18;
        if (pw_doc.obj[pw_ed.sel_primary].flags & PW_OF_ASPECT && pw_ed.drag_ow > 0)
            nh = pw_muldiv(nw, pw_ed.drag_oh, pw_ed.drag_ow);
        pw_undo_push();
        pw_doc.obj[pw_ed.sel_primary].w = nw;
        pw_doc.obj[pw_ed.sel_primary].h = nh;
        pw_update_title();
    } else if (pw_ed.drag_mode == 3) {
        int x1, y1, w, h, idx, sub;
        x1 = pw_inv_x(pw_ed.drag_x0);
        y1 = pw_inv_y(pw_ed.drag_y0);
        w = dx_pt; h = dy_pt;
        if (w < 12 && w > -12) w = 120;
        if (h < 12 && h > -12) h = 80;
        if (w < 0 && pw_ed.tool != PW_TOOL_LINE) { x1 += w; w = -w; }
        if (h < 0 && pw_ed.tool != PW_TOOL_LINE) { y1 += h; h = -h; }
        sub = (pw_ed.tool == PW_TOOL_LINE) ? PW_SHP_LINE :
              (pw_ed.tool == PW_TOOL_RECT) ? PW_SHP_RECT : PW_SHP_ELLIPSE;
        pw_undo_push();
        idx = pw_obj_add(PW_OBJ_SHAPE, pw_ed.cur_page, x1, y1, w, h);
        if (idx >= 0) {
            pw_doc.obj[idx].sub = (unsigned char)sub;
            pw_doc.obj[idx].fg = (unsigned char)pw_ed.fg_col;
            pw_doc.obj[idx].bg = (sub == PW_SHP_LINE) ? 0xFF : 14;
            pw_sel_one(idx);
            pw_ed.tool = PW_TOOL_SELECT;
        }
        pw_update_title();
    }
    pw_ed.drag_mode = 0;
    pw_repaint(4);
}
