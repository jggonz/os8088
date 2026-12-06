/* pw_tmpl.c - All 18 editable project templates (2 per each of 9 project types)
 * plus Blank option (PWX-01, PWX-12, PWX-20).
 * Template (PW_PROJ_CARD, 0) recreates BIRTHDAY.PWX from reference/main-vga.png!
 * Lives in the overlay (ovl_*).
 * #included by printwrk.c.
 */

static int ovl_add_txt(int page, int x, int y, int w, int h, const char *s,
                       int font, int sz, int style, int align, int fg)
{
    int i;
    i = pw_obj_add(PW_OBJ_TEXT, page, x, y, w, h);
    if (i < 0) return -1;
    pw_obj_set_text(i, s);
    pw_doc.obj[i].font = (unsigned char)font;
    pw_doc.obj[i].size_pt = (unsigned char)sz;
    pw_doc.obj[i].style = (unsigned char)style;
    pw_doc.obj[i].align = (unsigned char)align;
    pw_doc.obj[i].fg = (unsigned char)fg;
    return i;
}

static int ovl_add_clip(int page, int x, int y, int w, int h, int clip_id)
{
    int i;
    i = pw_obj_add(PW_OBJ_CLIP, page, x, y, w, h);
    if (i < 0) return -1;
    pw_doc.obj[i].sub = (unsigned char)clip_id;
    return i;
}

static int ovl_add_shp(int page, int sub, int x, int y, int w, int h,
                       int fg, int bg, int pat, int st)
{
    int i;
    i = pw_obj_add(PW_OBJ_SHAPE, page, x, y, w, h);
    if (i < 0) return -1;
    pw_doc.obj[i].sub = (unsigned char)sub;
    pw_doc.obj[i].fg = (unsigned char)fg;
    pw_doc.obj[i].bg = (unsigned char)bg;
    pw_doc.obj[i].pat = (unsigned char)pat;
    pw_doc.obj[i].stroke_pt = (unsigned char)st;
    return i;
}

/* tmpl: 0 = Primary template, 1 = Alternate template, 2 = Blank */
static int ovl_load_template(int proj, int tmpl, int paper, int orient)
{
    int sel, i;
    pw_doc_init(proj, paper, orient);
    sel = -1;

    if (tmpl == 2) {
        /* Blank document with clean defaults */
        pw_doc.pg[0].border_id = 0;
        pw_ed.has_file = 0;
        pw_ed.filename[0] = 0;
        pw_update_title();
        return PW_OK;
    }

    /* ---- 0: GREETING CARDS ---- */
    if (proj == PW_PROJ_CARD) {
        if (tmpl == 0) {
            /* BIRTHDAY.PWX — faithful match to reference/main-vga.png! */
            pw_doc.pg[0].border_id = 1; /* Floral vine & red flowers */
            pw_doc.pg[0].border_pt = 26;
            pw_doc.pg[1].border_id = 1;
            pw_doc.pg[1].border_pt = 20;
            pw_doc.pg[2].border_id = 1;
            pw_doc.pg[2].border_pt = 20;
            pw_doc.pg[3].border_id = 7; /* Simple back rule */

            /* Page 0 (Front): HAPPY BIRTHDAY! heading (selected by default!) */
            sel = ovl_add_txt(0, 72, 68, 468, 176, "HAPPY\nBIRTHDAY!",
                              4 /* Banner serif bold */, 64, PW_TS_BOLD, PW_AL_CENTER, 4 /* Red */);
            /* Stars flanking cake */
            ovl_add_clip(0, 146, 260, 44, 44, 7 /* Star */);
            ovl_add_clip(0, 420, 260, 44, 44, 7 /* Star */);
            /* Left & Right Balloons */
            ovl_add_clip(0, 56, 326, 136, 170, 1 /* Balloons */);
            ovl_add_clip(0, 420, 326, 136, 170, 1 /* Balloons */);
            /* Center 3-tier Birthday Cake with 3 candles */
            ovl_add_clip(0, 166, 290, 280, 324, 0 /* Cake */);
            /* Lower corner stars */
            ovl_add_clip(0, 76, 598, 40, 40, 7 /* Star */);
            ovl_add_clip(0, 496, 598, 40, 40, 7 /* Star */);
            /* Bottom script message */
            ovl_add_txt(0, 56, 650, 500, 68, "Have a wonderful day!",
                        3 /* Script italic */, 34, PW_TS_BOLD | PW_TS_ITALIC, PW_AL_CENTER, 1 /* Navy */);

            /* Page 1 (Inside Left): subtle gift art */
            ovl_add_clip(1, 216, 280, 180, 180, 2 /* Gift */);

            /* Page 2 (Inside Right): matching Hercules preview! */
            ovl_add_txt(2, 64, 150, 484, 180, "Wishing you a\nvery happy\nbirthday!",
                        3 /* Script */, 42, PW_TS_ITALIC, PW_AL_CENTER, 1);
            ovl_add_clip(2, 206, 370, 200, 200, 5 /* Flower */);
            ovl_add_clip(2, 236, 540, 140, 100, 6 /* Ribbon */);

            /* Page 3 (Back): publisher credit */
            ovl_add_txt(3, 96, 610, 420, 72, "Made with\nPrintWorks XT",
                        0, 20, PW_TS_ITALIC, PW_AL_CENTER, 8);
            os88_strcpy(pw_ed.filename, "BIRTHDAY.PWX", 13);
        } else {
            /* Template 2: Thank You Card */
            pw_doc.pg[0].border_id = 5; /* Hearts */
            pw_doc.pg[0].border_pt = 24;
            sel = ovl_add_txt(0, 72, 110, 468, 120, "THANK YOU!",
                              4, 58, PW_TS_BOLD, PW_AL_CENTER, 1);
            ovl_add_clip(0, 186, 260, 240, 240, 5 /* Flower */);
            ovl_add_txt(0, 72, 540, 468, 100, "Your kindness means\nso very much.",
                        3, 30, PW_TS_ITALIC, PW_AL_CENTER, 4);
            ovl_add_txt(2, 72, 240, 468, 160, "With warmest thanks\nand best wishes!",
                        3, 34, PW_TS_ITALIC, PW_AL_CENTER, 1);
            os88_strcpy(pw_ed.filename, "THANKYOU.PWX", 13);
        }
    }

    /* ---- 1: BANNERS ---- */
    else if (proj == PW_PROJ_BANNER) {
        pw_doc.pg[0].border_id = 2; /* Stars */
        pw_doc.pg[0].border_pt = 24;
        if (tmpl == 0) {
            /* Happy Birthday Banner (matches CGA concept!) */
            ovl_add_clip(0, 48, 56, 130, 176, 1 /* Balloons */);
            ovl_add_clip(0, 614, 56, 130, 176, 1 /* Balloons */);
            sel = ovl_add_txt(0, 186, 62, 420, 172, "HAPPY\nBIRTHDAY!",
                              4, 58, PW_TS_BOLD | PW_TS_AUTOFIT, PW_AL_CENTER, 4);
            os88_strcpy(pw_ed.filename, "BANNER.PWX", 13);
        } else {
            ovl_add_clip(0, 48, 72, 110, 140, 7 /* Star */);
            ovl_add_clip(0, 634, 72, 110, 140, 7 /* Star */);
            sel = ovl_add_txt(0, 170, 76, 452, 140, "WELCOME!",
                              5, 68, PW_TS_BOLD | PW_TS_OUTLINE | PW_TS_AUTOFIT, PW_AL_CENTER, 1);
            os88_strcpy(pw_ed.filename, "WELCOME.PWX", 13);
        }
    }

    /* ---- 2: SIGNS ---- */
    else if (proj == PW_PROJ_SIGN) {
        pw_doc.pg[0].border_id = 9; /* Thick & Thin */
        pw_doc.pg[0].border_pt = 20;
        if (tmpl == 0) {
            sel = ovl_add_txt(0, 56, 96, 500, 210, "YARD\nSALE",
                              5, 84, PW_TS_BOLD | PW_TS_SHADOW, PW_AL_CENTER, 4);
            ovl_add_clip(0, 206, 330, 200, 180, 61 /* Price Tag */);
            ovl_add_txt(0, 56, 540, 500, 140, "Saturday 8 AM - 3 PM\n412 Maple Street",
                        1, 32, PW_TS_BOLD, PW_AL_CENTER, 1);
            os88_strcpy(pw_ed.filename, "YARDSALE.PWX", 13);
        } else {
            pw_doc.tile_cols = 2; pw_doc.tile_rows = 2;
            sel = ovl_add_txt(0, 56, 120, 500, 180, "OPEN\nHOUSE",
                              5, 76, PW_TS_BOLD, PW_AL_CENTER, 1);
            ovl_add_clip(0, 196, 320, 220, 200, 24 /* House */);
            ovl_add_txt(0, 56, 560, 500, 120, "Sunday 1 PM - 4 PM\nAll Welcome!",
                        0, 30, 0, PW_AL_CENTER, 4);
            os88_strcpy(pw_ed.filename, "OPENHSE.PWX", 13);
        }
    }

    /* ---- 3: CALENDARS ---- */
    else if (proj == PW_PROJ_CALENDAR) {
#ifndef PW_HOST_TEST
        static int ymd[3];
#endif
        pw_doc.pg[0].border_id = 8; /* Double Line */
        pw_doc.pg[0].border_pt = 16;
#ifndef PW_HOST_TEST
        pw_clk_get(ymd);
        if (ymd[0] >= 1980 && ymd[0] <= 2099 && ymd[1] >= 1 && ymd[1] <= 12) {
            pw_doc.cal_year = ymd[0];
            pw_doc.cal_month = (unsigned char)ymd[1];
        }
#endif
        if (tmpl == 0) {
            pw_doc.cal_wstart = 0; /* Sunday start */
            sel = ovl_add_txt(0, 120, 48, 372, 64, "DECEMBER 2026",
                              4, 34, PW_TS_BOLD, PW_AL_CENTER, 1);
            ovl_add_clip(0, 52, 44, 68, 68, 8 /* Xmas Tree */);
            ovl_add_clip(0, 492, 44, 68, 68, 9 /* Bell */);
            os88_strcpy(pw_doc.cal_notes[14], "Card Party", PW_CAL_NOTE_LEN);
            os88_strcpy(pw_doc.cal_notes[24], "Holiday!", PW_CAL_NOTE_LEN);
            os88_strcpy(pw_ed.filename, "CALENDAR.PWX", 13);
        } else {
            pw_doc.cal_year = 2028; /* Leap year fixture */
            pw_doc.cal_month = 2;
            pw_doc.cal_wstart = 1; /* Monday start */
            sel = ovl_add_txt(0, 72, 48, 468, 64, "FEBRUARY 2028",
                              5, 34, PW_TS_BOLD, PW_AL_CENTER, 4);
            os88_strcpy(pw_doc.cal_notes[28], "Leap Day!", PW_CAL_NOTE_LEN);
            os88_strcpy(pw_ed.filename, "LEAPCAL.PWX", 13);
        }
        i = pw_obj_add(PW_OBJ_CAL, 0, 48, 130, 516, 590);
        if (i >= 0) pw_doc.obj[i].fg = 0;
    }

    /* ---- 4: LABELS ---- */
    else if (proj == PW_PROJ_LABELS) {
        pw_doc.page_w = 288; pw_doc.page_h = 144;
        pw_doc.margin_x = 18; pw_doc.margin_y = 18;
        pw_doc.pg[0].border_id = 7;
        pw_doc.pg[0].border_pt = 8;
        if (tmpl == 0) {
            ovl_add_clip(0, 18, 28, 76, 86, 5 /* Flower */);
            sel = ovl_add_txt(0, 102, 26, 168, 92, "J. Smith\n412 Maple St\nAnytown, CA",
                              0, 16, PW_TS_BOLD, PW_AL_LEFT, 1);
            os88_strcpy(pw_ed.filename, "LABELS.PWX", 13);
        } else {
            ovl_add_clip(0, 18, 30, 72, 80, 35 /* Floppy */);
            sel = ovl_add_txt(0, 98, 26, 172, 92, "os8088 Disk #1\nPrintWorks XT\n360 KB Backup",
                              2, 14, PW_TS_BOLD, PW_AL_LEFT, 0);
            os88_strcpy(pw_ed.filename, "DISKLBL.PWX", 13);
        }
    }

    /* ---- 5: LETTERHEAD ---- */
    else if (proj == PW_PROJ_LETTER) {
        pw_doc.pg[0].border_id = 0;
        if (tmpl == 0) {
            ovl_add_clip(0, 54, 42, 72, 72, 5 /* Flower */);
            sel = ovl_add_txt(0, 136, 46, 420, 42, "MAPLE STREET STUDIO",
                              4, 24, PW_TS_BOLD, PW_AL_LEFT, 1);
            ovl_add_txt(0, 136, 86, 420, 36, "412 Maple Street * Anytown, CA 94000 * (555) 014-8088",
                        1, 12, 0, PW_AL_LEFT, 8);
            ovl_add_shp(0, PW_SHP_LINE, 54, 126, 504, 0, 1, 0xFF, 0, 3);
            ovl_add_txt(0, 54, 168, 504, 120, "Dear Friend,\n\nThank you for visiting our studio.",
                        0, 16, 0, PW_AL_LEFT, 0);
            os88_strcpy(pw_ed.filename, "LETTERHD.PWX", 13);
        } else {
            ovl_add_clip(0, 54, 42, 72, 72, 34 /* PC/XT */);
            sel = ovl_add_txt(0, 136, 46, 420, 42, "XT COMPUTING CLUB",
                              5, 24, PW_TS_BOLD, PW_AL_LEFT, 0);
            ovl_add_shp(0, PW_SHP_LINE, 54, 120, 504, 0, 4, 0xFF, 0, 2);
            ovl_add_txt(0, 54, 150, 504, 96, "Monthly Newsletter & Meeting Notes",
                        1, 16, PW_TS_ITALIC, PW_AL_LEFT, 1);
            os88_strcpy(pw_ed.filename, "CLUBHEAD.PWX", 13);
        }
    }

    /* ---- 6: ENVELOPES ---- */
    else if (proj == PW_PROJ_ENVELOPE) {
        pw_doc.pg[0].border_id = 0;
        if (tmpl == 0) {
            ovl_add_txt(0, 36, 28, 220, 76, "J. Smith\n412 Maple St\nAnytown, CA 94000",
                        1, 13, 0, PW_AL_LEFT, 0);
            sel = ovl_add_txt(0, 240, 126, 320, 108, "A. Lovelace\n1843 Analytical Way\nLondon, UK",
                              0, 20, PW_TS_BOLD, PW_AL_LEFT, 1);
            ovl_add_clip(0, 588, 24, 68, 72, 38 /* Stamp */);
            os88_strcpy(pw_ed.filename, "ENVELOPE.PWX", 13);
        } else {
            ovl_add_clip(0, 32, 24, 56, 56, 34 /* PC/XT */);
            ovl_add_txt(0, 94, 28, 200, 68, "XT User Group\nPO Box 8088",
                        1, 12, 0, PW_AL_LEFT, 0);
            sel = ovl_add_txt(0, 240, 126, 320, 108, "Member Name\n123 Main Blvd\nSuite 477",
                              1, 18, PW_TS_BOLD, PW_AL_LEFT, 0);
            os88_strcpy(pw_ed.filename, "CLUBENV.PWX", 13);
        }
    }

    /* ---- 7: CERTIFICATES ---- */
    else if (proj == PW_PROJ_CERT) {
        pw_doc.pg[0].border_id = 3; /* Ornate Navy Certificate Border */
        pw_doc.pg[0].border_pt = 26;
        if (tmpl == 0) {
            sel = ovl_add_txt(0, 72, 68, 648, 80, "CERTIFICATE OF ACHIEVEMENT",
                              4, 34, PW_TS_BOLD, PW_AL_CENTER, 1);
            ovl_add_txt(0, 96, 160, 600, 44, "Proudly Presented To",
                        3, 24, PW_TS_ITALIC, PW_AL_CENTER, 8);
            ovl_add_txt(0, 72, 224, 648, 86, "Ada Lovelace",
                        3, 52, PW_TS_BOLD | PW_TS_ITALIC, PW_AL_CENTER, 4);
            ovl_add_txt(0, 96, 330, 600, 80, "For outstanding craftsmanship in\n8088 Desktop Publishing",
                        0, 22, 0, PW_AL_CENTER, 0);
            ovl_add_shp(0, PW_SHP_LINE, 110, 490, 210, 0, 0, 0xFF, 0, 1);
            ovl_add_txt(0, 110, 498, 210, 32, "Date: Dec 2026", 1, 14, 0, PW_AL_CENTER, 0);
            ovl_add_clip(0, 530, 386, 136, 150, 39 /* Award Seal */);
            os88_strcpy(pw_ed.filename, "CERT.PWX", 13);
        } else {
            sel = ovl_add_txt(0, 72, 72, 648, 80, "HONOR ROLL AWARD",
                              4, 38, PW_TS_BOLD, PW_AL_CENTER, 4);
            ovl_add_txt(0, 72, 210, 648, 80, "Student Name",
                        3, 48, PW_TS_BOLD, PW_AL_CENTER, 1);
            ovl_add_clip(0, 520, 370, 140, 140, 29 /* Trophy */);
            os88_strcpy(pw_ed.filename, "AWARD.PWX", 13);
        }
    }

    /* ---- 8: FLYERS ---- */
    else {
        pw_doc.pg[0].border_id = 12; /* Checkered */
        pw_doc.pg[0].border_pt = 20;
        if (tmpl == 0) {
            /* Bake Sale Flyer (matches chooser thumbnail!) */
            sel = ovl_add_txt(0, 56, 68, 500, 160, "BAKE\nSALE",
                              5, 74, PW_TS_BOLD, PW_AL_CENTER, 4);
            ovl_add_clip(0, 176, 250, 260, 240, 40 /* Cupcake */);
            ovl_add_txt(0, 56, 518, 500, 160, "Homemade Pies, Cakes & Cookies!\nSaturday 9 AM * Town Square",
                        0, 24, PW_TS_BOLD, PW_AL_CENTER, 1);
            os88_strcpy(pw_ed.filename, "BAKESALE.PWX", 13);
        } else {
            pw_doc.pg[0].border_id = 2; /* Stars */
            sel = ovl_add_txt(0, 56, 72, 500, 130, "CONCERT\nIN THE PARK",
                              4, 48, PW_TS_BOLD, PW_AL_CENTER, 1);
            ovl_add_clip(0, 196, 236, 220, 220, 58 /* Music */);
            ovl_add_txt(0, 56, 490, 500, 160, "Free Admission * Bring a Blanket!\nFriday Evening at 7 PM",
                        1, 24, 0, PW_AL_CENTER, 4);
            os88_strcpy(pw_ed.filename, "CONCERT.PWX", 13);
        }
    }

    if (sel >= 0) pw_sel_one(sel);
    pw_ed.has_file = 0;
    pw_ed.edit_seq = 0;
    pw_ed.saved_seq = 0;
    pw_update_title();
    return PW_OK;
}
