/* pw_geom.c - Physical document geometry, aspect-corrected screen transforms,
 * calendar math (1980..2099), label grids, banner/poster tiling, folded card
 * imposition, and deterministic typography layout (PWX-05, PWX-08..11, PWX-13).
 * #included by printwrk.c (single translation unit).
 */

/* ---- Calendar math (Sakamoto algorithm, 1980..2099, PWX-10) ------------- */

static int pw_is_leap(int year)
{
    if ((year % 4) != 0) return 0;
    if ((year % 100) != 0) return 1;
    return (year % 400) == 0;
}

static int pw_days_in_month(int year, int month)
{
    static const unsigned char dim[12] = {
        31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31
    };
    if (month < 1 || month > 12) return 30;
    if (month == 2 && pw_is_leap(year)) return 29;
    return (int)dim[month - 1];
}

/* Returns 0=Sunday .. 6=Saturday for (year, month 1..12, day 1..31). */
static int pw_day_of_week(int y, int m, int d)
{
    static const unsigned char t[12] = {
        0, 3, 2, 5, 0, 3, 5, 1, 4, 6, 2, 4
    };
    if (m < 3) y--;
    return (y + y / 4 - y / 100 + y / 400 + (int)t[m - 1] + d) % 7;
}

/* Column (0..6) of day 1 given week_start (0=Sun, 1=Mon), and row count (4..6). */
static int pw_cal_first_col(int year, int month, int wstart)
{
    int dow;
    dow = pw_day_of_week(year, month, 1);
    return (dow - wstart + 7) % 7;
}

static int pw_cal_row_count(int year, int month, int wstart)
{
    int cells;
    cells = pw_cal_first_col(year, month, wstart) + pw_days_in_month(year, month);
    return (cells + 6) / 7;
}

/* ---- Sheet / Imposition / Tiling geometry (PWX-08, PWX-09, PWX-11) ------ */

/* Physical printer sheet dimensions in points (always portrait Letter/A4/Env). */
static void pw_sheet_size_pt(int *sw, int *sh)
{
    if (pw_doc.paper_kind == PW_PAPER_A4) {
        *sw = 595; *sh = 842;
    } else if (pw_doc.paper_kind == PW_PAPER_ENV10) {
        *sw = 684; *sh = 297;
    } else {
        *sw = 612; *sh = 792;
    }
    if (pw_doc.proj_type != PW_PROJ_CARD && pw_doc.orient == 1 && *sw < *sh) {
        int t;
        t = *sw; *sw = *sh; *sh = t;
    }
}

/* Total physical output sheets for the current project. */
static int pw_total_sheets(void)
{
    if (pw_doc.proj_type == PW_PROJ_CARD) {
        if (pw_doc.fold_mode == PW_FOLD_QUARTER)
            return 1;
        if (pw_doc.fold_mode == PW_FOLD_HALF)
            return 2; /* Sheet 1 = Outside (Back+Front), Sheet 2 = Inside (L+R) */
    }
    if (pw_doc.proj_type == PW_PROJ_BANNER) {
        return pw_doc.banner_pages > 0 ? (int)pw_doc.banner_pages : 1;
    }
    if (pw_doc.proj_type == PW_PROJ_SIGN) {
        int c, r;
        c = pw_doc.tile_cols > 0 ? (int)pw_doc.tile_cols : 1;
        r = pw_doc.tile_rows > 0 ? (int)pw_doc.tile_rows : 1;
        return c * r;
    }
    return pw_doc.num_pages > 0 ? (int)pw_doc.num_pages : 1;
}

/* Imposition descriptor for greeting card panel `p` (0=Front,1=InL,2=InR,3=Back)
 * on physical `sheet` (0-based). Returns 1 if panel appears on this sheet,
 * filling rect (x,y,w,h in sheet pt) and rot180 (1 if upside-down for fold). */
static int pw_card_impose(int sheet, int panel, int *rx, int *ry, int *rw, int *rh, int *rot180)
{
    static int sw, sh;
    int hw, hh;
    pw_sheet_size_pt(&sw, &sh);
    hw = sw / 2;
    hh = sh / 2;
    *rot180 = 0;

    if (pw_doc.fold_mode == PW_FOLD_QUARTER) {
        if (sheet != 0) return 0;
        /* Standard quarter-fold: top row rotated 180 deg so folding down then
         * in half puts Front upright on outside, Inside L/R upright inside! */
        if (panel == 0) { *rx = hw; *ry = hh; *rw = hw; *rh = hh; *rot180 = 0; return 1; } /* Front */
        if (panel == 3) { *rx = 0;  *ry = hh; *rw = hw; *rh = hh; *rot180 = 0; return 1; } /* Back */
        if (panel == 1) { *rx = 0;  *ry = 0;  *rw = hw; *rh = hh; *rot180 = 1; return 1; } /* Inside L */
        if (panel == 2) { *rx = hw; *ry = 0;  *rw = hw; *rh = hh; *rot180 = 1; return 1; } /* Inside R */
        return 0;
    }
    if (pw_doc.fold_mode == PW_FOLD_HALF) {
        /* Landscape sheet folded vertically in half:
         * Sheet 0 (outside): left = Back (3), right = Front (0)
         * Sheet 1 (inside):  left = Inside L (1), right = Inside R (2) */
        int lw, lh;
        lw = (sw > sh) ? sw : sh;
        lh = (sw > sh) ? sh : sw;
        hw = lw / 2;
        if (sheet == 0) {
            if (panel == 3) { *rx = 0;  *ry = 0; *rw = hw; *rh = lh; return 1; }
            if (panel == 0) { *rx = hw; *ry = 0; *rw = hw; *rh = lh; return 1; }
            return 0;
        }
        if (sheet == 1) {
            if (panel == 1) { *rx = 0;  *ry = 0; *rw = hw; *rh = lh; return 1; }
            if (panel == 2) { *rx = hw; *ry = 0; *rw = hw; *rh = lh; return 1; }
            return 0;
        }
        return 0;
    }
    /* No fold: 1 panel per sheet */
    if (sheet == panel) {
        *rx = 0; *ry = 0; *rw = sw; *rh = sh;
        return 1;
    }
    return 0;
}

/* Label grid cell rectangle (0-based idx) in sheet points (PWX-11). */
static int pw_label_rect(int idx, int *rx, int *ry, int *rw, int *rh)
{
    int cols, rows, r, c;
    cols = pw_doc.lbl_cols > 0 ? (int)pw_doc.lbl_cols : 2;
    rows = pw_doc.lbl_rows > 0 ? (int)pw_doc.lbl_rows : 5;
    if (idx < 0 || idx >= cols * rows)
        return 0;
    r = idx / cols;
    c = idx % cols;
    *rx = pw_doc.margin_x + c * (pw_doc.lbl_w + pw_doc.lbl_gx);
    *ry = pw_doc.margin_y + r * (pw_doc.lbl_h + pw_doc.lbl_gy);
    *rw = pw_doc.lbl_w;
    *rh = pw_doc.lbl_h;
    return 1;
}

/* Check if any visible object on `page` extends outside printable margins (PWX-13). */
static int pw_check_printable(int page)
{
    int i, mx, my, rx2, ry2, n;
    mx = pw_doc.margin_x;
    my = pw_doc.margin_y;
    rx2 = pw_doc.page_w - mx;
    ry2 = pw_doc.page_h - my;
    n = 0;
    for (i = 0; i < (int)pw_doc.num_objs; i++) {
        struct pw_obj *o;
        o = &pw_doc.obj[i];
        if (o->page != (unsigned char)page || !(o->flags & PW_OF_VISIBLE))
            continue;
        if (o->x < mx || o->y < my || o->x + o->w > rx2 || o->y + o->h > ry2)
            n++;
    }
    return n;
}

/* ---- Screen viewport <-> Document points mapping (aspect-aware!) -------- */
/* Screen scale: base 72 pt = 72 px at 100% on VGA (1:1).
 * So screen X px = pw_muldiv(pt, zoom_pct, 100) * 1/1 -> actually let's scale
 * cleanly: 100% zoom = 1 px per 2 pt? Wait: Letter is 612x792 pt.
 * In `main-vga.png`, Letter at 50% fits nicely in ~276x356 px inside VGA 640x480!
 * 612 * 50 / 110 = 278 px; 792 * 50 / 110 = 360 px!
 * Even cleaner: define base DPI = 64 px per inch (72 pt) at 100%, so:
 *   50% -> 32 px/in -> Letter 8.5" x 11" = 272 x 352 px on VGA! (EXACT match to main-vga.png!)
 *   On EGA (35:48 Y aspect), 272 x (352*35/48) = 272 x 256 px (fits EGA 640x350 perfectly!)
 *   On Hercules (29:45 Y aspect), fits 720x348 cleanly!
 *   On CGA (5:12 Y aspect), 32 px/in X, 13.3 px/in Y -> fits 640x200 cleanly!
 */

struct pw_xform {
    int ox, oy;                 /* screen/device pixel origin of page (0,0) */
    int sx_num, sx_den;         /* X: px = ox + muldiv(pt, sx_num, sx_den) */
    int sy_num, sy_den;         /* Y: py = oy + muldiv(pt, sy_num, sy_den) */
    int clip_x1, clip_y1, clip_x2, clip_y2;
    int mono;                   /* 1 = explicit monochrome art & patterns */
    int is_printer;             /* 1 = 1bpp printer band (no handles/guides) */
    int rot180;                 /* 1 = 180-deg rotated panel imposition */
    int pan_w, pan_h;           /* page_w, page_h in pt (for rot180) */
};

static struct pw_xform pw_xf;

static void pw_xform_screen(int win_ox, int win_oy)
{
    int pw_px, ph_px, vx, vy, vw, vh;
    pw_xf.sx_num = pw_ed.zoom_pct * 8;
    pw_xf.sx_den = 900;         /* at 100%: 800/900 = 8/9 px/pt = 64 px/in */
    pw_xf.sy_num = pw_muldiv(pw_xf.sx_num, pw_lay.asp_num, pw_lay.asp_den);
    pw_xf.sy_den = pw_xf.sx_den;
    if (pw_xf.sy_num < 8) pw_xf.sy_num = 8;

    pw_px = pw_muldiv(pw_doc.page_w, pw_xf.sx_num, pw_xf.sx_den);
    ph_px = pw_muldiv(pw_doc.page_h, pw_xf.sy_num, pw_xf.sy_den);

    vx = win_ox + pw_lay.can_x + pw_lay.rul_sz;
    vy = win_oy + pw_lay.can_y + pw_lay.rul_sz;
    vw = pw_lay.can_w - pw_lay.rul_sz;
    vh = pw_lay.can_h - pw_lay.rul_sz;

    pw_xf.ox = vx + (vw - pw_px) / 2 - pw_ed.scroll_x;
    pw_xf.oy = vy + (vh - ph_px) / 2 - pw_ed.scroll_y;
    if (pw_px > vw - 16)
        pw_xf.ox = vx + 8 - pw_ed.scroll_x;
    if (ph_px > vh - 12)
        pw_xf.oy = vy + 6 - pw_ed.scroll_y;

    pw_xf.clip_x1 = vx;
    pw_xf.clip_y1 = vy;
    pw_xf.clip_x2 = vx + vw - 1;
    pw_xf.clip_y2 = vy + vh - 1;
    pw_xf.mono = (pw_lay.bpp < 4) ? 1 : 0;
    pw_xf.is_printer = 0;
    pw_xf.rot180 = 0;
    pw_xf.pan_w = pw_doc.page_w;
    pw_xf.pan_h = pw_doc.page_h;
}

static int pw_tx(int pt_x)
{
    if (pw_xf.rot180)
        pt_x = pw_xf.pan_w - pt_x;
    return pw_xf.ox + pw_muldiv(pt_x, pw_xf.sx_num, pw_xf.sx_den);
}

static int pw_ty(int pt_y)
{
    if (pw_xf.rot180)
        pt_y = pw_xf.pan_h - pt_y;
    return pw_xf.oy + pw_muldiv(pt_y, pw_xf.sy_num, pw_xf.sy_den);
}

static int pw_tw(int pt_w)
{
    return pw_muldiv(pt_w, pw_xf.sx_num, pw_xf.sx_den);
}

static int pw_th(int pt_h)
{
    return pw_muldiv(pt_h, pw_xf.sy_num, pw_xf.sy_den);
}

static int pw_inv_x(int scr_x)
{
    return pw_muldiv(scr_x - pw_xf.ox, pw_xf.sx_den, pw_xf.sx_num);
}

static int pw_inv_y(int scr_y)
{
    return pw_muldiv(scr_y - pw_xf.oy, pw_xf.sy_den, pw_xf.sy_num);
}

/* ---- Deterministic typography metrics in document points (PWX-05) ------- */

static int pw_char_adv_seg(unsigned fseg, int strike, int size_pt, int style, int ch)
{
    int fh, adv, pt;
    fh = pw_font_h(fseg, strike);
    if (fh < 6) fh = 12;
    adv = pw_font_adv(fseg, strike, ch);
    if (style & PW_TS_BOLD) adv += 1;
    if (style & PW_TS_OUTLINE) adv += 1;
    pt = pw_muldiv(adv, size_pt, fh);
    if (pt < 2) pt = 2;
    return pt;
}

static int pw_char_adv_pt(int font_id, int size_pt, int style, int ch)
{
    return pw_char_adv_seg(pw_ensure_font(), font_id, size_pt, style, ch);
}

static int pw_str_width_pt(int font_id, int size_pt, int style, const char *s, int len)
{
    int i, w;
    w = 0;
    for (i = 0; i < len && s[i] != 0; i++)
        w += pw_char_adv_pt(font_id, size_pt, style, (unsigned char)s[i]);
    return w;
}
