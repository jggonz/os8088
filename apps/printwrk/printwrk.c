/* ============================================================================
 * PrintWorks XT - Desktop Publishing for os8088 (apps/printwrk/printwrk.c)
 * Single C translation unit (SPEC.md 73, docs/PRINTWORKS-SPEC.md).
 * ==========================================================================*/
#include "pw.h"
#include "pw_doc.c"
#include "pw_geom.c"
#include "pw_vec.c"
#include "pw_render.c"
#include "pw_pwx.c"
#include "pw_tmpl.c"
#include "pw_print.c"
#include "pw_ui.c"
#include "pw_dlg.c"

/* ---- Native os8088 5-menu bar (MENU_APPMAX = 5) ------------------------- */
static const char *pw_nm_file[6] = {
    "New Project...", "Open...", "Save", "Save As...", "Import Graphic...", "Exit"
};
static const char *pw_nm_edit[6] = {
    "Undo", "Redo", "Cut", "Copy", "Paste", "Delete"
};
static const char *pw_nm_insert[4] = {
    "Text Box", "Clipart...", "Page Border...", "Calendar Setup..."
};
static const char *pw_nm_layout[5] = {
    "Page Setup...", "Bring to Front", "Send to Back", "Align Center", "Object Props..."
};
static const char *pw_nm_print[4] = {
    "Print Preview...", "Print Setup...", "Print to ESC/P", "Export PBM"
};

static struct os88_menuset pw_mset = {
    "PrintWorks", 0, 5, {
        { "File",   pw_nm_file,   6 },
        { "Edit",   pw_nm_edit,   6 },
        { "Insert", pw_nm_insert, 4 },
        { "Layout", pw_nm_layout, 5 },
        { "Print",  pw_nm_print,  4 }
    }
};

static struct os88_class pw_wcls = {
    OS88_CLASS_LEN,
    OS88_WF_SIZABLE | OS88_WF_OWNBG | OS88_WF_KEEPH,
    os88_t_paint, os88_t_onkey, os88_t_onclick, os88_t_about,
    os88_t_onwake, os88_t_onclose, os88_t_onmouseup, os88_t_onresize,
    0, 0, os88_t_ontimer, 0, os88_t_onwheel
};

static int pw_prefer_tbl[6] = {
    632, 430,  /* VGA 640x480 */
    712, 304,  /* Hercules 720x348 */
    632, 176   /* CGA 640x200 */
};

static char pw_title_buf[44];

/* ---- Lazy asset part loaders (safe with movable parts) ------------------ */

static unsigned pw_ensure_font(void)
{
    if (pw_font_seg == 0) {
        if (!os88_part_lazyok(PW_PART_FONT)) return 0;
        if (os88_part_fetch(PW_PART_FONT) == 0) {
            pw_font_seg = os88_part_seg(PW_PART_FONT);
            os88_part_movable(PW_PART_FONT);
        }
    }
    return pw_font_seg;
}

static unsigned pw_ensure_fonthd(void)
{
    if (pw_ed.low_mem) return 0; /* Keep 256 KB XT clean without OOM toast */
    if (pw_fonthd_seg == 0) {
        if (!os88_part_lazyok(PW_PART_FONTHD)) return 0;
        if (os88_part_fetch(PW_PART_FONTHD) == 0) {
            pw_fonthd_seg = os88_part_seg(PW_PART_FONTHD);
            os88_part_movable(PW_PART_FONTHD);
        }
    }
    return pw_fonthd_seg;
}

static unsigned pw_ensure_vec(void)
{
    if (pw_vec_seg == 0) {
        if (!os88_part_lazyok(PW_PART_VEC)) return 0;
        if (os88_part_fetch(PW_PART_VEC) == 0) {
            pw_vec_seg = os88_part_seg(PW_PART_VEC);
            os88_part_movable(PW_PART_VEC);
        }
    }
    return pw_vec_seg;
}

static unsigned pw_ensure_thumb(void)
{
    if (pw_thumb_seg == 0) {
        if (!os88_part_lazyok(PW_PART_THUMB)) return 0;
        if (os88_part_fetch(PW_PART_THUMB) == 0) {
            pw_thumb_seg = os88_part_seg(PW_PART_THUMB);
            os88_part_movable(PW_PART_THUMB);
            bx_setart2(pw_thumb_seg);
        }
    }
    return pw_thumb_seg;
}

static unsigned pw_ensure_choos(void)
{
    if (pw_choos_seg == 0) {
        if (!os88_part_lazyok(PW_PART_CHOOS)) return 0;
        if (os88_part_fetch(PW_PART_CHOOS) == 0) {
            pw_choos_seg = os88_part_seg(PW_PART_CHOOS);
            os88_part_movable(PW_PART_CHOOS);
        }
    }
    return pw_choos_seg;
}

static void pw_drop_choos(void)
{
    if (pw_choos_seg != 0) {
        os88_part_drop(PW_PART_CHOOS);
        pw_choos_seg = 0;
        bx_setart2(pw_thumb_seg);
    }
}

/* Fetch every lazy part the document and the current view will draw from,
 * HERE - at the top of os88_paint(), before a band is opened - and never at
 * the bottom of a render. A first fetch is the loader, a floppy read and an
 * LZ4 unpack on the UI task's stack (STK0_SIZE = 512, SPEC.md 2.1), and the
 * render that used to trigger it was already ~430 bytes down: F5 on a fresh
 * BIRTHDAY.PWX, then a click on Sheet Imposition, fetched PWFONT.BIN from
 * pw_char_adv() under pw_render_text_obj() on the imposed sheet's back panel
 * and went through task 0's canary (STACK OVERFLOW, 3 of 3; PRINTWORKS-SPEC
 * 2.1). The renderer's own pw_ensure_*() calls stay as a safety net: once a
 * part is in, each is one compare. */
static void pw_preload_parts(void)
{
    int i, t, text, clip;
    if (pw_ed.view == PW_VIEW_CHOOSER || pw_ed.view == PW_VIEW_HELP)
        return;                  /* neither draws the document */
    text = 0;
    clip = 0;
    for (i = 0; i < (int)pw_doc.num_objs; i++) {
        t = (int)pw_doc.obj[i].type;
        if (t == PW_OBJ_TEXT || t == PW_OBJ_CAL) text = 1;
        else if (t == PW_OBJ_CLIP) clip = 1;
    }
    if (text) {
        pw_ensure_font();
        pw_ensure_fonthd();
    }
    if (clip) pw_ensure_vec();
    if (pw_ed.view == PW_VIEW_ARTPICK ||
        (pw_ed.view == PW_VIEW_EDITOR && pw_ed.insp_tab == PW_INSP_ART))
        pw_ensure_thumb();
}

static void pw_set_status(const char *s)
{
    os88_strcpy(pw_ed.status_msg, s, 48);
}

static void pw_update_title(void)
{
    int p;
    os88_strcpy(pw_title_buf, "PrintWorks XT - ", 44);
    p = os88_strlen(pw_title_buf);
    os88_strcpy(pw_title_buf + p,
                pw_ed.filename[0] ? pw_ed.filename : "UNTITLED.PWX",
                44 - p);
    if (pw_doc_is_dirty()) {
        p = os88_strlen(pw_title_buf);
        if (p + 2 < 44) {
            pw_title_buf[p] = '*';
            pw_title_buf[p + 1] = 0;
        }
    }
    if (pw_ed.win != 0)
        os88_wm_title(pw_ed.win, pw_title_buf);
}

/* Repaint after an input callback (key, click, menu command, file answer).
 *
 * NOT FROM INSIDE IT. The callback is already deep - ovl_handle_click() under
 * the kernel's click dispatch - and the paint below it renders whole pages,
 * so the two together reached 438 of task 0's 512 bytes (STK0_SIZE, SPEC.md
 * 2.1) on Sheet Imposition, measured with tests/pwdlgstk.py. The wake
 * (SPEC.md 74.1) runs os88_onwake() from the UI task's own event loop,
 * shallower than either, and coalesces: keys queued behind this one are
 * handled first and the window is painted once.
 *
 * The paint is CLIPPED. A callback runs under the gfx lock with no clip
 * region armed, so painting unclipped wrote over every window in front of
 * ours - the Standard File dialog ovl_menu_exec() had just opened among
 * them: Ctrl+O left a focused chooser that was never seen. clip_set() cuts
 * every primitive to the part of our content nothing covers and says -1 when
 * none of it shows; the kernel sends W_PAINT for that part when it is
 * uncovered. Never call this from os88_paint(). */
static void pw_paint_clipped(void)
{
    pw_ed.dirty_paint = 0;
    if (os88_wm_clip_set(pw_ed.win) == 0)
        os88_paint(pw_ed.win);
}

static void pw_repaint(int flags)
{
    pw_ed.dirty_paint |= flags;
    if (pw_ed.win == 0)
        return;
    if (os88_wm_wake(pw_ed.win) == 0)
        return;
    pw_paint_clipped();          /* the ring was full: paint where we stand */
}

/* ---- OS88 Callbacks ----------------------------------------------------- */

void os88_onmove(unsigned was, unsigned now)
{
    if (pw_band_seg == was) { pw_band_seg = now; bx_bseg = now; }
    if (pw_undo_seg == was) pw_undo_seg = now;
    if (pw_imp_seg  == was) pw_imp_seg  = now;
    /* Re-read movable part segments */
    pw_core_seg  = os88_part_seg(PW_PART_CORE);
    if (pw_font_seg)   pw_font_seg   = os88_part_seg(PW_PART_FONT);
    if (pw_fonthd_seg) pw_fonthd_seg = os88_part_seg(PW_PART_FONTHD);
    if (pw_vec_seg)   pw_vec_seg   = os88_part_seg(PW_PART_VEC);
    if (pw_thumb_seg) {
        pw_thumb_seg = os88_part_seg(PW_PART_THUMB);
        bx_setart2(pw_thumb_seg);
    }
    if (pw_choos_seg)
        pw_choos_seg = os88_part_seg(PW_PART_CHOOS);
}

void pw_alertdone(int btn)
{
    if (pw_ed.pending_action == 1) { /* Close */
        pw_ed.pending_action = 0;
        if (btn == 0) { /* Save */
            ovl_menu_exec(0, 2);
            if (!pw_doc_is_dirty())
                os88_wm_close(pw_ed.win);
        } else if (btn == 1) { /* Discard */
            pw_ed.saved_seq = pw_ed.edit_seq;
            os88_wm_close(pw_ed.win);
        }
    }
}

void *os88_main(void)
{
    static struct os88_video vid;
    static struct os88_place arg_pl;
    static char arg_name[13];
    int wx, wy, ww, wh, avail_kb, i;
    void *win;

    os88_memset(&pw_ed, 0, sizeof(pw_ed));
    pw_ed.sel_primary = -1;
    pw_ed.open_menu = -1;
    pw_ed.fg_col = 4; /* Red */
    pw_ed.bg_col = 15;
    pw_ed.zoom_pct = 50;
    pw_ed.show_margins = 1;

    /* Default print settings */
    pw_prn.dest = PW_PRN_FILE_ESCP;
    pw_prn.quality = PW_QUAL_STD;
    pw_prn.copies = 1;
    pw_prn.page_from = 1;
    pw_prn.page_to = 1;
    pw_prn.continuous = 1;
    pw_prn.show_fold = 1;
    os88_strcpy(pw_prn.out_name, "PRINT.PRN", 13);

    /* Probe LPT1..LPT3 safely */
    for (i = 0; i < 3; i++)
        pw_ed.lpt_base[i] = pw_lpt_probe(i);

    os88_video(&vid);
    pw_core_seg = os88_part_seg(PW_PART_CORE);

    /* Size heap claims honestly for both 640 KB and 256 KB XTs */
    avail_kb = (int)os88_mem_largest_kb();
    pw_ed.low_mem = (avail_kb < 140) ? 1 : 0;

    pw_band_seg = os88_mem_claim(pw_ed.low_mem ? 4 : 16);
    if (pw_band_seg != 0) {
        pw_band_cap = pw_ed.low_mem ? 4096 : 16384;
        os88_mem_movable(pw_band_seg, 1);
        bx_setup(pw_band_seg, 0, pw_band_cap, pw_core_seg, vid.bpp);
    } else {
        pw_band_cap = sizeof(pw_band_fallback);
        bx_setup(0, pw_band_fallback, pw_band_cap, pw_core_seg, vid.bpp);
    }
    gk_init(vid.bpp);
    if (vid.bpp >= 4)
        gk_theme(pw_roles_col);

    /* Claim movable Undo ring (40 KB = 16 full undo levels on 640K XT; 10 KB = 4 on 256K) */
    pw_undo_cap = pw_ed.low_mem ? 4 : PW_UNDO_SLOTS;
    pw_undo_seg = os88_mem_claim_p(OS88_BYTES_PARA((unsigned)pw_undo_cap * (unsigned)PW_SNAP_SZ));
    if (pw_undo_seg == 0 && pw_undo_cap > 4) {
        pw_undo_cap = 4;
        pw_undo_seg = os88_mem_claim_p(OS88_BYTES_PARA(4 * PW_SNAP_SZ));
    }
    if (pw_undo_seg != 0)
        os88_mem_movable(pw_undo_seg, 1);
    else
        pw_undo_cap = 0;

    /* Window fills desktop cleanly between menu bar (y=20) and dock_top */
    wx = 0;
    wy = OS88_MBAR_H;
    ww = vid.w;
    wh = vid.dock_top - OS88_MBAR_H;
    if (wh < 160) wh = vid.h - OS88_MBAR_H;

    /* Preload birthday card so editor is immediately populated, or open arg file */
    if (os88_arg_file(arg_name, &arg_pl) == 0 && arg_name[0] != 0) {
        os88_file_goto_q_mark(arg_pl.clus, arg_pl.vol);
        if (ovl_pwx_load(arg_name) != PW_OK)
            ovl_load_template(PW_PROJ_CARD, 0, PW_PAPER_LETTER, 0);
        pw_ed.view = PW_VIEW_EDITOR;
    } else {
        ovl_load_template(PW_PROJ_CARD, 0, PW_PAPER_LETTER, 0);
        pw_ed.view = PW_VIEW_CHOOSER; /* PWX-01: native launch opens Project Chooser */
    }

    os88_strcpy(pw_title_buf, "PrintWorks XT - BIRTHDAY.PWX", 44);
    win = os88_wm_create(wx, wy, ww, wh, pw_title_buf, &pw_wcls);
    if (win == 0) {
        if (pw_band_seg) os88_mem_free(pw_band_seg);
        if (pw_undo_seg) os88_mem_free(pw_undo_seg);
        return 0;
    }
    pw_ed.win = win;
    os88_wm_prefer(win, pw_prefer_tbl);
    os88_wm_minsize(win, 320, 150);
    os88_menu_set(win, &pw_mset);
    pw_update_title();
    return win;
}

void os88_paint(void *win)
{
    static struct os88_pt org;
    static struct os88_size sz;
    static struct os88_video vid;
    int bw, rows, y, h;

    if (os88_wm_geom(win, &sz) < 0)
        return;
    os88_wm_content(win, &org);
    os88_wm_display(win, &vid);

    ovl_compute_layout(sz.w, sz.h, vid.kind, vid.bpp);
    if (pw_ed.view == PW_VIEW_CHOOSER) {
        if (pw_lay.prof != PW_PROF_CGA) pw_ensure_choos();
    } else if (pw_choos_seg != 0) {
        pw_drop_choos();
    }
    pw_preload_parts();
    /* Align band width to multiple of 8 (bx_new contract) */
    bw = sz.w & ~7;
    if (bw < 8) return;

    rows = bx_rows(org.x, org.y, bw, sz.h);
    if (rows < 8) rows = 8;

    for (y = 0; y < sz.h; y += rows) {
        h = sz.h - y;
        if (h > rows) h = rows;
        bx_new(org.x, org.y + y, bw, h, -1);
        ovl_paint_strip(org.x, org.y);
        bx_out();
    }
    os88_wm_grow(win);
}

void os88_onclick(int x, int y, void *win)
{
    static struct os88_pt org;
    os88_wm_content(win, &org);
    ovl_handle_click(org.x, org.y, x, y);
}

void os88_onmouseup(int x, int y, void *win)
{
    static struct os88_pt org;
    os88_wm_content(win, &org);
    ovl_handle_mouseup(org.x, org.y, x, y);
}

void os88_onkey(int ascii, int scan, void *win)
{
    (void)win;
    pw_ed.status_msg[0] = 0;

    /* Global function keys (PWX-03) */
    if (scan == 0x3B) { pw_ed.help_page = 0; pw_ed.view = PW_VIEW_HELP; pw_repaint(4); return; } /* F1 */
    if (scan == 0x3C) { ovl_menu_exec(0, 2); pw_repaint(4); return; }                             /* F2 Save */
    if (scan == 0x3D) { pw_ed.view = PW_VIEW_ARTPICK; pw_repaint(4); return; }                    /* F3 Art */
    if (scan == 0x3F) { pw_ed.view = PW_VIEW_PREVIEW; pw_repaint(4); return; }                    /* F5 Preview */
    if (scan == 0x43) { pw_ed.view = PW_VIEW_PRINT; pw_repaint(4); return; }                      /* F9 Print */
    if (scan == 0x44) { /* F10 activates in-window menu bar */
        pw_ed.open_menu = (pw_ed.open_menu >= 0) ? -1 : 0;
        pw_ed.menu_hl = 0;
        pw_repaint(4);
        return;
    }

    /* Active menu keyboard navigation */
    if (pw_ed.open_menu >= 0) {
        int n, lm;
        lm = pw_ed.open_menu;
        if (pw_lay.prof == PW_PROF_CGA) {
            static const unsigned char cm[6] = { 0, 1, 3, 4, 5, 6 };
            lm = (int)cm[lm];
        }
        n = ovl_menu_nitems(lm);
        if (ascii == 27) pw_ed.open_menu = -1;
        else if (scan == 0x48) pw_ed.menu_hl = (pw_ed.menu_hl + n - 1) % n;
        else if (scan == 0x50) pw_ed.menu_hl = (pw_ed.menu_hl + 1) % n;
        else if (scan == 0x4B) {
            int mc = (pw_lay.prof == PW_PROF_CGA) ? 6 : PW_INMENU_COUNT;
            pw_ed.open_menu = (pw_ed.open_menu + mc - 1) % mc;
            pw_ed.menu_hl = 0;
        } else if (scan == 0x4D) {
            int mc = (pw_lay.prof == PW_PROF_CGA) ? 6 : PW_INMENU_COUNT;
            pw_ed.open_menu = (pw_ed.open_menu + 1) % mc;
            pw_ed.menu_hl = 0;
        } else if (ascii == '\r') {
            int it = pw_ed.menu_hl;
            pw_ed.open_menu = -1;
            ovl_menu_exec(lm, it);
        }
        pw_repaint(4);
        return;
    }

    /* Modal view keyboard */
    if (pw_ed.view != PW_VIEW_EDITOR) {
        ovl_key_modal(ascii, scan);
        pw_repaint(4);
        return;
    }

    /* Cancel active drag or text edit on Escape (PWX-03) */
    if (ascii == 27) {
        pw_ed.drag_mode = 0;
        pw_ed.editing_txt = 0;
        pw_ed.tool = PW_TOOL_SELECT;
        pw_set_status("Cancelled");
        pw_repaint(4);
        return;
    }

    /* Inline text typing into selected text object */
    if (pw_ed.editing_txt && pw_ed.sel_primary >= 0) {
        if (ascii == '\r') {
            pw_undo_push();
            pw_obj_edit_char(pw_ed.sel_primary, pw_ed.txt_cursor, '\n');
            pw_update_title();
        } else if (ascii == 8 || (ascii >= 32 && ascii <= 126)) {
            pw_undo_push();
            pw_obj_edit_char(pw_ed.sel_primary, pw_ed.txt_cursor, ascii);
            pw_update_title();
        }
        pw_repaint(4);
        return;
    }

    /* Control shortcuts (Ctrl+N/O/S/Z/Y/X/C/V/D/P) */
    if (ascii == 14) { ovl_menu_exec(0, 0); pw_repaint(4); return; } /* Ctrl+N */
    if (ascii == 15) { ovl_menu_exec(0, 1); pw_repaint(4); return; } /* Ctrl+O */
    if (ascii == 19) { ovl_menu_exec(0, 2); pw_repaint(4); return; } /* Ctrl+S */
    if (ascii == 26) { ovl_menu_exec(1, 0); pw_repaint(4); return; } /* Ctrl+Z */
    if (ascii == 25) { ovl_menu_exec(1, 1); pw_repaint(4); return; } /* Ctrl+Y */
    if (ascii == 24) { ovl_menu_exec(1, 2); pw_repaint(4); return; } /* Ctrl+X */
    if (ascii == 3)  { ovl_menu_exec(1, 3); pw_repaint(4); return; } /* Ctrl+C */
    if (ascii == 22) { ovl_menu_exec(1, 4); pw_repaint(4); return; } /* Ctrl+V */
    if (ascii == 4)  { ovl_menu_exec(1, 5); pw_repaint(4); return; } /* Ctrl+D */
    if (ascii == 16) { ovl_menu_exec(6, 1); pw_repaint(4); return; } /* Ctrl+P */

    /* Object cycling (Tab) & keyboard editing */
    if (ascii == '\t') { pw_sel_cycle(1); pw_repaint(4); return; }
    if (scan == 0x53)  { pw_obj_delete_sel(); pw_repaint(4); return; } /* Del */
    if (scan == 0x4B)  { pw_obj_move_sel(-6, 0); pw_repaint(4); return; }
    if (scan == 0x4D)  { pw_obj_move_sel(6, 0); pw_repaint(4); return; }
    if (scan == 0x48)  { pw_obj_move_sel(0, -6); pw_repaint(4); return; }
    if (scan == 0x50)  { pw_obj_move_sel(0, 6); pw_repaint(4); return; }
    if (ascii == '\r' && pw_ed.sel_primary >= 0) {
        if (pw_doc.obj[pw_ed.sel_primary].type == PW_OBJ_TEXT) {
            pw_ed.editing_txt = 1;
            pw_ed.txt_cursor = (int)pw_doc.obj[pw_ed.sel_primary].txt_len;
            pw_set_status("Editing text (Esc done)");
        } else {
            pw_ed.view = PW_VIEW_OBJPROP;
        }
        pw_repaint(4);
        return;
    }
    if (ascii == '+' || ascii == '=') {
        if (pw_ed.zoom_pct < 150) pw_ed.zoom_pct += 25;
        pw_repaint(4);
    } else if (ascii == '-') {
        if (pw_ed.zoom_pct > 25) pw_ed.zoom_pct -= 25;
        pw_repaint(4);
    } else if (ascii == 't' || ascii == 'T') {
        pw_ed.tool = PW_TOOL_TEXT; pw_repaint(4);
    } else if (ascii == 'b' || ascii == 'B') {
        pw_ed.view = PW_VIEW_BORDER; pw_repaint(4);
    }
}

void os88_oncmd(int item, int menu, void *win)
{
    (void)win;
    if (menu == 0) { /* File */
        if (item == 0) ovl_menu_exec(0, 0);
        else if (item == 1) ovl_menu_exec(0, 1);
        else if (item == 2) ovl_menu_exec(0, 2);
        else if (item == 3) ovl_menu_exec(0, 3);
        else if (item == 4) ovl_menu_exec(0, 5);
        else if (item == 5) ovl_menu_exec(0, 7);
    } else if (menu == 1) { /* Edit */
        if (item <= 4) ovl_menu_exec(1, item);
        else ovl_menu_exec(1, 6);
    } else if (menu == 2) { /* Insert */
        if (item == 0) { pw_ed.tool = PW_TOOL_TEXT; pw_set_status("Text tool"); }
        else if (item == 1) pw_ed.view = PW_VIEW_ARTPICK;
        else if (item == 2) pw_ed.view = PW_VIEW_BORDER;
        else if (item == 3) pw_ed.view = PW_VIEW_CALSET;
    } else if (menu == 3) { /* Layout */
        if (item == 0) pw_ed.view = PW_VIEW_PAGESET;
        else if (item == 1) ovl_obj_order(1);
        else if (item == 2) ovl_obj_order(0);
        else if (item == 3) ovl_obj_align(1);
        else if (item == 4) pw_ed.view = PW_VIEW_OBJPROP;
    } else if (menu == 4) { /* Print */
        ovl_menu_exec(6, item);
    }
    pw_repaint(4);
}

void os88_onfile(int mode, const char *name, unsigned size_lo, unsigned size_hi, void *win)
{
    (void)mode; (void)size_lo; (void)size_hi; (void)win;
    if (name == 0 || name[0] == 0) return;
    if (pw_ed.fdlg_purpose == 0) ovl_pwx_load(name);
    else if (pw_ed.fdlg_purpose == 1) ovl_pwx_save(name, 0);
    else if (pw_ed.fdlg_purpose == 2) ovl_import_image(name);
    else if (pw_ed.fdlg_purpose == 3) ovl_pwx_save(name, 1);
    pw_ed.view = PW_VIEW_EDITOR;
    pw_repaint(4);
}

int os88_onclose(void *win)
{
    if (pw_doc_is_dirty()) {
        pw_ed.pending_action = 1;
        if (pw_ask("Save changes before closing?", win, 2 /* OS88UI_ASAVE */) == 0)
            return 0; /* refused; pw_alertdone will finish close */
    }
    if (pw_band_seg) { os88_mem_free(pw_band_seg); pw_band_seg = 0; }
    if (pw_undo_seg) { os88_mem_free(pw_undo_seg); pw_undo_seg = 0; }
    if (pw_imp_seg)  { os88_mem_free(pw_imp_seg);  pw_imp_seg  = 0; }
    return 1;
}

void os88_onresize(int w, int h, void *win)
{
    (void)w; (void)h;
    pw_repaint(4);
    (void)win;
}

void os88_ontimer(void *win)
{
    (void)win;
}

/* pw_repaint()'s wake: the UI task's event loop, lock free. A W_PAINT that
 * came first does not clear dirty_paint - it was clipped to its own damage -
 * so a requested repaint is never lost to one. */
void os88_onwake(void *win)
{
    if (pw_ed.dirty_paint == 0 || win != pw_ed.win)
        return;
    os88_gfx_lock();
    pw_paint_clipped();
    os88_gfx_unlock();
}

void os88_onwheel(int notches, void *win)
{
    int ny;
    (void)win;
    ny = pw_ed.scroll_y + notches * 24;
    if (ny < 0) ny = 0;
    if (ny > 600) ny = 600;
    if (ny != pw_ed.scroll_y) {
        pw_ed.scroll_y = ny;
        pw_repaint(4);
    }
}

static const char *pw_about_lines[5] = {
    "PrintWorks XT",
    "Desktop Publishing for os8088",
    "Cards, Banners, Calendars & Printing",
    "8086 / 4.77 MHz XT Native C Package",
    0
};

void os88_about(void *win)
{
    os88_about_card(win, pw_about_lines);
}
