/* PrintWorks XT - shared contracts, data structures, and declarations.
 * Strict SmallerC / 8086 subset (SPEC.md 73): no long/float/double, no &local,
 * no struct assignment/by-value args, static buffers for addressable data.
 */
#ifndef PW_H
#define PW_H

#ifndef PW_HOST_TEST
#include "os88.h"
#include "gk.h"
#endif
#include "pw_art_ids.h"

/* ---- Limits & constants ------------------------------------------------- */
#define PW_MAX_PAGES     4
#define PW_MAX_OBJS      40
#define PW_TEXT_CAP      1536
#define PW_CAL_NOTE_LEN  12
#define PW_CAL_DAYS      31
#define PW_MAX_IMPORTS   2
#define PW_IMP_CAP       8192   /* bytes per import slot in import claim */
#define PW_UNDO_SLOTS    16     /* 640 KB XT target (4 on 256 KB XT) */
#define PW_CLIP_OBJ_MAX  8      /* internal object clipboard capacity */

/* Project types (PWX-01) */
#define PW_PROJ_CARD     0
#define PW_PROJ_BANNER   1
#define PW_PROJ_SIGN     2
#define PW_PROJ_CALENDAR 3
#define PW_PROJ_LABELS   4
#define PW_PROJ_LETTER   5
#define PW_PROJ_ENVELOPE 6
#define PW_PROJ_CERT     7
#define PW_PROJ_FLYER    8
#define PW_PROJ_COUNT    9

/* Paper kinds */
#define PW_PAPER_LETTER  0      /* 612 x 792 pt (8.5 x 11 in) */
#define PW_PAPER_A4      1      /* 595 x 842 pt */
#define PW_PAPER_ENV10   2      /* 684 x 297 pt (9.5 x 4.125 in) */
#define PW_PAPER_CUSTOM  3

/* Fold modes (PWX-08) */
#define PW_FOLD_NONE     0
#define PW_FOLD_HALF     1      /* 2-panel side-fold (Front/Back, Inside L/R) */
#define PW_FOLD_QUARTER  2      /* 4-panel quarter-fold on 1 sheet */

/* Object types */
#define PW_OBJ_NONE      0
#define PW_OBJ_TEXT      1
#define PW_OBJ_CLIP      2
#define PW_OBJ_SHAPE     3
#define PW_OBJ_IMPORT    4
#define PW_OBJ_CAL       5
#define PW_OBJ_VEC       6      /* imported scalable .SVG vector graphic */

/* Shape subtypes */
#define PW_SHP_LINE      0
#define PW_SHP_RECT      1
#define PW_SHP_RRECT     2
#define PW_SHP_ELLIPSE   3

/* Text style bits */
#define PW_TS_BOLD       0x01
#define PW_TS_ITALIC     0x02
#define PW_TS_OUTLINE    0x04
#define PW_TS_SHADOW     0x08
#define PW_TS_AUTOFIT    0x10

/* Text alignment */
#define PW_AL_LEFT       0
#define PW_AL_CENTER     1
#define PW_AL_RIGHT      2

/* Object flags */
#define PW_OF_VISIBLE    0x01
#define PW_OF_ASPECT     0x02
#define PW_OF_LOCKED     0x04
#define PW_OF_FLIPH      0x08
#define PW_OF_FLIPV      0x10
#define PW_OF_MASKWHITE  0x20

/* Tools (left toolbox) */
#define PW_TOOL_SELECT   0
#define PW_TOOL_TEXT     1
#define PW_TOOL_CLIP     2
#define PW_TOOL_LINE     3
#define PW_TOOL_RECT     4
#define PW_TOOL_ELLIPSE  5
#define PW_TOOL_FILL     6
#define PW_TOOL_ZOOM     7
#define PW_TOOL_COUNT    8

/* Inspector tabs */
#define PW_INSP_ART      0
#define PW_INSP_TEXT     1
#define PW_INSP_PAGE     2

/* Views / modal screens */
#define PW_VIEW_EDITOR   0
#define PW_VIEW_CHOOSER  1
#define PW_VIEW_PREVIEW  2
#define PW_VIEW_PRINT    3
#define PW_VIEW_PAGESET  4
#define PW_VIEW_CALSET   5
#define PW_VIEW_LBLSET   6
#define PW_VIEW_BANSET   7
#define PW_VIEW_ENVSET   8
#define PW_VIEW_OBJPROP  9
#define PW_VIEW_HELP     10
#define PW_VIEW_BORDER   11
#define PW_VIEW_ARTPICK  12
#define PW_VIEW_TEXTEDIT 13

/* Display profile IDs */
#define PW_PROF_VGA      0      /* 640x480x4 */
#define PW_PROF_EGA      1      /* 640x350x4 */
#define PW_PROF_HERC     2      /* 720x348x1 */
#define PW_PROF_CGA      3      /* 640x200x1 */

/* Printer output targets & quality */
#define PW_PRN_FILE_ESCP 0      /* Print to .PRN (Epson ESC/P) */
#define PW_PRN_FILE_PBM  1      /* Export portable PBM (P4) */
#define PW_PRN_LPT1      2
#define PW_PRN_LPT2      3
#define PW_PRN_LPT3      4

#define PW_QUAL_STD      0      /* 60 DPI ESC K */
#define PW_QUAL_HIGH     1      /* 120 DPI ESC L */
#define PW_QUAL_DRAFT    2      /* 60 DPI fast draft */

/* Error codes */
#define PW_OK            0
#define PW_ERR_IO       -1
#define PW_ERR_FMT      -2
#define PW_ERR_CRC      -3
#define PW_ERR_VER      -4
#define PW_ERR_UNSUP    -5
#define PW_ERR_MEM      -6
#define PW_ERR_FULL     -7
#define PW_ERR_CANCEL   -8

/* Parts indices (matching printwrk.asm CC_PARTS_BEGIN 6) */
#define PW_PART_CORE     0
#define PW_PART_OVL      1
#define PW_PART_FONT     2
#define PW_PART_VEC      3
#define PW_PART_THUMB    4
#define PW_PART_CHOOS    5
#define PW_PART_FONTHD   6

/* ---- Data structures (never copied by value!) --------------------------- */

struct pw_obj {
    unsigned id;
    unsigned char type;
    unsigned char page;
    unsigned char group_id;
    unsigned char flags;
    int x, y, w, h;             /* document points (1 in = 72 pt) */
    unsigned char rot;          /* 0..3 x 90 deg CW */
    unsigned char fg;           /* 0..15 EGA color */
    unsigned char bg;           /* 0..15 or 0xFF = no fill */
    unsigned char pat;          /* 0..7 pattern id */
    /* Type-specific fields */
    unsigned txt_off;           /* offset in doc.text_pool */
    unsigned txt_len;           /* length in doc.text_pool */
    unsigned char font;         /* 0..7 */
    unsigned char size_pt;      /* 8..96 */
    unsigned char style;        /* PW_TS_* */
    unsigned char align;        /* PW_AL_* */
    unsigned char lead_pct;     /* 100..200 (default 120) */
    unsigned char sub;          /* shape subtype, clipart id, or import slot */
    unsigned char stroke_pt;    /* 0..8 */
    unsigned char tint;         /* 0xFF = original colors, else 0..15 */
};

struct pw_page_cfg {
    unsigned char border_id;    /* 0 = none, 1..16 */
    unsigned char border_col;   /* 0..15 */
    unsigned char border_pt;    /* border thickness in pt (8..36) */
    unsigned char bg_col;       /* 15 = white paper */
};

struct pw_imp_slot {
    unsigned char used;
    unsigned char mask_white;
    int w, h;
    unsigned off;               /* byte offset inside pw_imp_seg */
    unsigned bytes;
};

struct pw_doc {
    unsigned char proj_type;
    unsigned char paper_kind;
    unsigned char orient;       /* 0 portrait, 1 landscape */
    unsigned char fold_mode;    /* PW_FOLD_* */
    int page_w, page_h;         /* logical design panel/page size in pt */
    int margin_x, margin_y;     /* printable margin in pt (default 36 = 0.5") */
    unsigned char num_pages;    /* 1..PW_MAX_PAGES */
    unsigned char num_objs;     /* 0..PW_MAX_OBJS */
    unsigned next_id;
    unsigned char next_group;
    /* Banner / Poster / Calendar / Label / Envelope settings */
    unsigned char banner_pages; /* 1..8 */
    unsigned char banner_cont;  /* 1 continuous tractor, 0 cut-sheet */
    unsigned char tile_cols;    /* 1..3 */
    unsigned char tile_rows;    /* 1..3 */
    unsigned char overlap_pt;   /* 0..36 */
    unsigned char cut_marks;    /* 0/1 */
    int cal_year;               /* 1980..2099 */
    unsigned char cal_month;    /* 1..12 */
    unsigned char cal_wstart;   /* 0=Sun, 1=Mon */
    unsigned char lbl_rows;     /* 1..10 */
    unsigned char lbl_cols;     /* 1..4 */
    int lbl_w, lbl_h;           /* pt */
    int lbl_gx, lbl_gy;         /* gutter pt */
    unsigned char lbl_start;    /* 1..lbl_rows*lbl_cols */
    unsigned char lbl_repeat;   /* 1=repeat panel on all labels */
    unsigned char env_feed;     /* 0=center landscape, 1=left, 2=portrait */
    /* Per-page configs */
    struct pw_page_cfg pg[PW_MAX_PAGES];
    /* Objects */
    struct pw_obj obj[PW_MAX_OBJS];
    /* Text storage pool */
    unsigned text_used;
    char text_pool[PW_TEXT_CAP];
    /* Calendar day notes (1..31) */
    char cal_notes[PW_CAL_DAYS][PW_CAL_NOTE_LEN];
    /* Imported raster slots */
    struct pw_imp_slot imp[PW_MAX_IMPORTS];
};

/* Editor UI & session state (strictly separate from persistent document) */
struct pw_rect { int x1, y1, x2, y2; };

struct pw_layout {
    int win_w, win_h;
    int prof;                   /* PW_PROF_* */
    int bpp;
    int asp_num, asp_den;       /* Y display aspect multiplier */
    /* Chrome rectangles (window-relative) */
    int mbar_y, mbar_h;
    int tbar_y, tbar_h;
    int lbar_x, lbar_w;
    int rbar_x, rbar_w;
    int bbar_y, bbar_h;
    int sbar_y, sbar_h;
    int can_x, can_y, can_w, can_h;
    int rul_sz;                 /* ruler bar thickness (14 on VGA/EGA/Herc, 10 CGA) */
    int clip_cols, clip_rows;   /* 2x4 VGA, 2x3 EGA/Herc, modal CGA */
};

struct pw_print_cfg {
    int dest;                   /* PW_PRN_* */
    int quality;                /* PW_QUAL_* */
    int copies;                 /* 1..9 */
    int page_from, page_to;     /* 1-based sheet range */
    int continuous;             /* banner continuous tractor feed */
    int show_fold;              /* draw fold guides on preview */
    int preview_sheet;          /* 0=finished card/page, 1=physical imposed sheet */
    char out_name[13];          /* 8.3 file name for Print-to-File / PBM */
};

struct pw_ed {
    void *win;
    int view;                   /* PW_VIEW_* */
    int cur_page;               /* 0..doc.num_pages-1 */
    int tool;                   /* PW_TOOL_* */
    int insp_tab;               /* PW_INSP_* */
    int art_cat;                /* 0..7 */
    int art_page;               /* 0..1 (for EGA 6/page) */
    int sel_mask_lo, sel_mask_hi; /* bitmask of selected objects 0..31 (and 32..39) */
    int sel_primary;            /* primary selected object index, or -1 */
    int fg_col;                 /* active palette color 0..15 */
    int bg_col;                 /* active fill color 0..15 or 0xFF */
    int pat_id;                 /* active pattern 0..7 */
    int zoom_pct;               /* 25, 50, 75, 100, 150 */
    int scroll_x, scroll_y;     /* scroll offset in screen px */
    int grid_snap;              /* 0=off, 18=1/4", 36=1/2" */
    int show_margins;           /* printable area dashed box */
    int show_grid;
    /* Drag / rubber-band transaction state */
    int drag_mode;              /* 0=none, 1=move, 2=resize, 3=create */
    int drag_handle;            /* 0..7 handle index */
    int drag_x0, drag_y0;       /* start screen coord */
    int drag_cx, drag_cy;       /* current screen coord */
    int drag_ox, drag_oy, drag_ow, drag_oh; /* original pt bounds */
    /* Active in-window menu popup */
    int open_menu;              /* -1 = none, 0..7 */
    int menu_hl;                /* highlighted menu item */
    /* Active inline text editing */
    int editing_txt;            /* 1 = typing into sel_primary text box */
    int txt_cursor;             /* caret offset within object's text */
    /* Dirty / file / undo state */
    char filename[13];          /* current 8.3 name, empty = untitled */
    int has_file;
    unsigned edit_seq;
    unsigned saved_seq;
    int pending_action;         /* 0=none, 1=close, 2=new, 3=open */
    int fdlg_purpose;           /* 0=open pwx, 1=save pwx, 2=import img, 3=collect */
    /* Chooser / dialog state */
    int ch_proj;                /* 0..8 */
    int ch_tmpl;                /* 0=template A, 1=template B, 2=blank */
    int ch_paper;               /* 0=Letter, 1=A4 */
    int ch_orient;              /* 0=Portrait, 1=Landscape */
    int dlg_focus;              /* keyboard focus index in modal dialog */
    int help_page;              /* 0..3 */
    int prev_sheet_idx;         /* sheet index in Print Preview */
    /* Status & diagnostics */
    char status_msg[48];
    int dirty_paint;            /* bitmask: 1=canvas, 2=chrome, 4=all */
    int low_mem;                /* 1 if 256 KB class machine */
    unsigned lpt_base[3];       /* probed LPT1..3 bases */
    int last_err;
};

/* ---- Assembly externs (breadxt/draw.inc, pw_native.inc, pw_lpt.inc, pw_draw.inc) ---- */
#ifndef PW_HOST_TEST
extern unsigned bx_bseg;
extern unsigned char bx_map[16];
extern unsigned char bx_mono[16];
void bx_setup(unsigned seg, void *band, unsigned cap, unsigned artseg, int bpp);
void bx_setart2(unsigned seg);
int  bx_rows(int x, int y, int w, int h);
void bx_new(int x, int y, int w, int h, int colour);
void bx_fill(int x1, int y1, int x2, int y2, int colour);
void bx_dither(int x1, int y1, int x2, int y2, int c1, int c2, int pat);
void bx_dots(int x1, int y1, int x2, int y2, int step, int colour);
int  bx_spr(int x, int y, int id);
unsigned bx_size(int id);
int  bx_text(int x, int y, const char *s, int colour, int font);
int  bx_twidth(const char *s, int font);
int  bx_fonth(int font);
int  bx_artstr(int id, int n, char *buf);
int  bx_out(void);
const char *bx_str(const char *s);

int      pw_muldiv(int a, int b, int c);
unsigned pw_crc16(const void *buf, unsigned len);
unsigned pw_crc16_seg(unsigned seg, unsigned off, unsigned len, unsigned init);
void     pw_memmove(void *dst, const void *src, unsigned n);
void     pw_far_zero(unsigned seg, unsigned off, unsigned n);
void     pw_far_copy(unsigned dseg, unsigned doff, unsigned sseg, unsigned soff, unsigned n);
int      pw_ask(const char *msg, void *win, int buttons);
void     pw_clk_get(int *ymd);
int      pw_img_decode(unsigned src_seg, unsigned src_len, unsigned dst_seg,
                       unsigned dst_max, int *info3);

unsigned pw_lpt_probe(int port_idx);
int      pw_lpt_status(unsigned base);
int      pw_lpt_send(unsigned base, const void *buf, unsigned len, int timeout_ticks);

void pw_pband_set(unsigned seg, unsigned stride, int w_px, int y0, int h_px);
void pw_pband_off(void);
void pw_clip_set(int x1, int y1, int x2, int y2);
void pw_clip_clear(void);
void pw_strip_y(int *y0, int *y1);
int  pw_vec_copy(unsigned vseg, int idx, void *dst, int cap);
void pw_px(int x, int y, int col);
void pw_rect_pat(int x1, int y1, int x2, int y2, int fg, int bg, int pat);
void pw_line(int x0, int y0, int x1, int y1, int col, int thick);
void pw_ellipse(int cx, int cy, int rx, int ry, int stroke, int fill, int pat, int thick);
int  pw_font_adv(unsigned fseg, int font_id, int ch);
int  pw_font_h(unsigned fseg, int font_id);
void pw_glyph(unsigned fseg, int font_id, int ch, int x, int y,
              int sc_num, int sc_den, int col, int style, int rot);
void pw_clip_blit(unsigned cseg, int idx, int mono_mode, int x, int y,
                  int dst_w, int dst_h, int flip, int rot, int tint);
void pw_imp_blit(unsigned iseg, unsigned ioff, int sw, int sh, int mask_white,
                 int x, int y, int dst_w, int dst_h, int flip, int rot);
void pw_bdr_tile(unsigned core_seg, int art_id, int x, int y, int dst_w, int dst_h);
void pw_pband_escp(unsigned pseg, unsigned stride, int w_px, int y_off,
                   int rows_avail, unsigned char *dst_col);
#endif

/* ---- Global static instances (owned by printwrk.c) ---------------------- */
static struct pw_doc       pw_doc;
static struct pw_ed        pw_ed;
static struct pw_layout    pw_lay;
static struct pw_print_cfg pw_prn;

/* Heap claim segments (all movable via os88_onmove; 0 = not claimed) */
static unsigned pw_band_seg;
static unsigned pw_band_cap;
static unsigned pw_undo_seg;
static int      pw_undo_cap;    /* number of snapshots that fit */
static int      pw_undo_head;   /* next slot to write */
static int      pw_undo_count;  /* valid undo steps behind head */
static int      pw_redo_count;  /* valid redo steps ahead of head */
static unsigned pw_imp_seg;     /* imported raster pool */
static unsigned pw_core_seg;    /* Part 0 PWCORE.BIN */
static unsigned pw_font_seg;    /* Part 2 PWFONT.BIN (Small+Med ~18 KB) */
static unsigned pw_fonthd_seg;  /* Part 6 PWFONTHD.BIN (Large 24..34px HD) */
static unsigned pw_vec_seg;     /* Part 3 PWVEC.BIN (all 64 vector clipart items) */
static unsigned pw_thumb_seg;   /* Part 4 PWTHUMB.BIN */
static unsigned pw_choos_seg;   /* Part 5 PWCHOOS.BIN (only while Chooser open) */

/* Imported .SVG vector pool (persisted in .PWX optional 'SV' chunk) */
#define PW_SVEC_CAP 1536
static unsigned char pw_svec_buf[PW_SVEC_CAP];
static unsigned      pw_svec_used;

/* Static fallback band (used if heap claim refused on 256 KB machine) */
static unsigned char pw_band_fallback[1024];

/* Shared transient scratch buffer (4608 B) — NEVER used simultaneously by
 * save/load, undo pack/unpack, text compaction, or print streaming. */
#define PW_SCRATCH_CAP 4608
static unsigned char pw_scratch[PW_SCRATCH_CAP];

/* Document font names (short static table) */
static const char *pw_font_names[PW_FONT_COUNT] = {
    "Roman", "Sans", "Courier", "Script",
    "Banner", "Poster", "Narrow", "Charter"
};

static const char *pw_cat_names[PW_CAT_COUNT] = {
    "Celebrations", "Holidays", "Nature", "Home & School",
    "Business", "Food & Party", "Animals", "Symbols"
};

static const char *pw_proj_names[PW_PROJ_COUNT] = {
    "Greeting Cards", "Banners", "Signs", "Calendars", "Labels",
    "Letterhead", "Envelopes", "Certificates", "Flyers"
};

static const char *pw_bdr_names[PW_BDR_COUNT + 1] = {
    "None", "Floral", "Stars", "Certificate", "Ribbons",
    "Hearts", "Balloons", "Simple", "Double", "Thick/Thin",
    "Dashed", "Dotted", "Checkered", "Diamonds", "Scallop",
    "Art Deco", "Shadow Box"
};

static const char *pw_month_names[12] = {
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
};

/* Forward declarations of key cross-module functions */
static unsigned pw_ensure_font(void);
static unsigned pw_ensure_clip(int clip_id);
static unsigned pw_ensure_thumb(void);
static void pw_repaint(int flags);
static void pw_set_status(const char *s);
static void pw_update_title(void);

/* Overlay forward declarations (ovl_*) */
static int  ovl_load_template(int proj, int tmpl, int paper, int orient);
static int  ovl_pwx_save(const char *name, int collect_mode);
static int  ovl_pwx_load(const char *name);
static int  ovl_import_image(const char *name);
static int  ovl_print_run(void);
static void ovl_paint_modal(int ox, int oy);
static void ovl_click_modal(int mx, int my);
static void ovl_key_modal(int ascii, int scan);
static void ovl_menu_exec(int menu, int item);
static void ovl_paint_strip(int ox, int oy);
static void ovl_handle_click(int ox, int oy, int sx, int sy);
static void ovl_handle_mouseup(int ox, int oy, int sx, int sy);
static void ovl_draw_border(int page);
static void ovl_render_cal_obj(struct pw_obj *o);
static void ovl_render_sheet(int sheet_idx, int dx, int dy, int dw, int dh,
                             int mono_mode, int is_printer);
static void ovl_text_compact(void);
static void ovl_obj_copy_sel(void);
static void ovl_obj_paste(int offset_pt);
static void ovl_obj_order(int to_front);
static void ovl_obj_group(int do_group);
static void ovl_obj_align(int mode);
static void ovl_obj_distribute(int horiz);
static void ovl_compute_layout(int cw, int ch, int vid_kind, int bpp);
static int  ovl_menu_nitems(int m);

#endif
