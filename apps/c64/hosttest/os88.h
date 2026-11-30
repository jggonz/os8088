/* A STUB apps/cc/os88.h for C64's host harness (apps/c64/hosttest/
 * c64uitest.c). Same names, same shapes, no poisoning of long/float (the host
 * needs printf). Only what c64.c and its parts use, and IT GROWS WITH EVERY
 * API THE PROGRAM TOUCHES, in the same edit as the thunk (LESSONS.md 7): a
 * shim added to the package without its stub here fails to LINK, which is the
 * failure you want.
 *
 * The MODEL OF THE GLASS is not here - it is in c64uitest.c, which defines
 * every function below. This file is only the declarations, so that c64.c
 * compiles against the same shapes on the host and on the 8086. */
#ifndef OS88_H
#define OS88_H

struct os88_pt   { int x, y; };
struct os88_size { int w, h; };
struct os88_rect { int x1, y1, x2, y2; };
struct os88_video { int w, h, dock_top, kind, bpp; };
struct os88_place { unsigned clus; int vol; };
struct os88_mouse  { int x, y, btn; };
struct os88_find {
    char name[13];
    unsigned char attr;
    unsigned type;
    unsigned clus;
    unsigned size_lo, size_hi;
    unsigned rsvd;
};

#define OS88_MENU_MAX 5
struct os88_menu    { const char *title; const char **items; int nitems; };
struct os88_menuset { const char *name; int oncmd; int nmenus;
                      struct os88_menu menu[OS88_MENU_MAX]; };

#define OS88_MBAR_H   20
#define OS88_TITLE_H  18
#define OS88_BLACK     0
#define OS88_BLUE      1
#define OS88_GREEN     2
#define OS88_CYAN      3
#define OS88_RED       4
#define OS88_MAGENTA   5
#define OS88_BROWN     6
#define OS88_LGRAY     7
#define OS88_DGRAY     8
#define OS88_LBLUE     9
#define OS88_LGREEN   10
#define OS88_LCYAN    11
#define OS88_LRED     12
#define OS88_LMAGENTA 13
#define OS88_YELLOW   14
#define OS88_WHITE    15
#define OS88_VID_VGA   0
#define OS88_VID_HERC  1
#define OS88_VID_CGA   2
#define OS88_CPU_8086  0
#define OS88_CPU_286   1
#define OS88_CPU_386   2
#define OS88_MENU_DIS  1
#define OS88_FDLG_OPEN 0
#define OS88_FDLG_SAVE 1
#define OS88_FT_FILE   0
#define OS88_FT_PKG    1
#define OS88_FT_DIR    2
#define OS88_FT_UP     3
#define OS88_FERR_OK      0
#define OS88_FERR_NOENT   4

void *os88_main(void);
void os88_paint(void *win);
void os88_onkey(int ascii, int scan, void *win);
void os88_onclick(int x, int y, void *win);
void os88_oncmd(int item, int menu, void *win);
void os88_about(void *win);
void os88_onwake(void *win);
void os88_onfile(int mode, const char *name,
                 unsigned size_lo, unsigned size_hi, void *win);
void os88_worker(void *win);

void os88_gfx_lock(void);
void os88_gfx_unlock(void);
void os88_set_color(int c);
void os88_gfx_pen(int disabled);
void os88_gfx_fill(int x1, int y1, int x2, int y2);
void os88_gfx_frame(int x1, int y1, int x2, int y2);
int  os88_gfx_scroll(int x1, int y1, int x2, int y2, int dy);
int  os88_gfx_blit1(const void *bits, int stride, int x, int y, int w, int rows);
void os88_font_run(int x, int y, const char *s, int ink, int paper);
void os88_font_str(int x, int y, const char *s);

/* the window CLASS (SPEC.md 11.104) - apps/cc/os88.h's, mirrored */
struct os88_class {
    unsigned len, style;
    void (*paint)(void), (*onkey)(void), (*onclick)(void), (*about)(void),
         (*onwake)(void), (*onclose)(void), (*onmouseup)(void),
         (*onresize)(void), (*onrclick)(void), (*onsize)(void),
         (*ontimer)(void), (*ondrag)(void), (*onwheel)(void);
};
#define OS88_CLASS_LEN 30
#define OS88_WF_SIZABLE 0x0004
#define OS88_WF_NOSNAP  0x0010
#define OS88_WF_SAVEU   0x0020
#define OS88_WF_OWNBG   0x0040
#define OS88_WF_KEEPH   0x0080
#define OS88_WF_QUIET   0x1000
#define OS88_WF_1BPP    0x2000
#define OS88_WF_NOANIM  0x4000
#define OS88_WFB_SIZABLE 2
#define OS88_WFB_NOSNAP  4
#define OS88_WFB_SAVEU   5
#define OS88_WFB_OWNBG   6
#define OS88_WFB_KEEPH   7
#define OS88_WFB_QUIET   12
#define OS88_WFB_1BPP    13
void os88_t_paint(void);
void os88_t_onkey(void);
void os88_t_onclick(void);
void os88_t_about(void);
void os88_t_onwake(void);
void os88_t_onclose(void);
void os88_t_onmouseup(void);
void os88_t_onresize(void);
void os88_t_ontimer(void);
void os88_t_onwheel(void);
void os88_wm_flag(void *win, int bit, int on);
void *os88_wm_create(int x, int y, int w, int h, const char *title,
                     struct os88_class *cls);
void os88_wm_content(void *win, struct os88_pt *o);
int  os88_wm_geom(void *win, struct os88_size *s);
int  os88_wm_damage(void *win, struct os88_rect *r);
int  os88_wm_clip_set(void *win);
int  os88_wm_wake(void *win);
void os88_wm_destroy(void *win);
void os88_wm_close(void *win);   /* SPEC.md 75.2 - close YOUR OWN window */
int  os88_fullscreen(void *win, int enter);
void os88_menu_set(void *win, struct os88_menuset *set);
void os88_wm_prefer(void *win, const int *table);

int  os88_task_spawn(void *win);
int  os88_task_restartable(int on);   /* SPEC.md 66.6.2 - a stub here:
                                       * the host has no heap to compact */
void os88_task_sleep(int ticks);
void os88_task_alive(void *win);
int  os88_toast(const char *text, int ticks);
int  os88_cpu(void);
void os88_video(struct os88_video *v);
unsigned os88_ticks(void);
/* os88_key_down - SPEC.md 9.7's key-state map. The first call arms it and
 * always answers 0 (C64-SPEC §7.2's rule 1: it is asked once, from
 * os88_main). Advice, not an oracle. The harness models both. */
int  os88_key_down(int scan);

/* the joystick (SPEC.md 137.4), mirrored from apps/cc/os88.h */
struct os88_joyrd { char x, y; unsigned char btn, press, dir, pad; };
int os88_joy_find(void);
int os88_joy_read(int stick, struct os88_joyrd *rec);
#define OS88_JOYA_X1   1
#define OS88_JOYA_Y1   2
#define OS88_JOYA_X2   4
#define OS88_JOYA_Y2   8
#define OS88_JOYD_LEFT  1
#define OS88_JOYD_RIGHT 2
#define OS88_JOYD_UP    4
#define OS88_JOYD_DOWN  8
#define OS88_JOYT_2B     0
#define OS88_JOYT_2X2B   1

/* SPEC.md 11.2.1.1's full-screen chord, mirrored from apps/cc/os88.h */
#define OS88_SCAN_ENTER 0x1C
#define OS88_SCAN_ALT   0x38
int  os88_snd_caps(void);                        /* SND_CAP_* bits (11.4) */
int  os88_snd_tone(int hz, int ticks, int prio);

/* the system clipboard (SPEC.md 55) - Edit > Copy and Edit > Paste (7.7) */
int  os88_clip_put(const void *text, unsigned len);
int  os88_clip_get(void *buf, unsigned cap);
int  os88_clip_put_seg(unsigned seg, unsigned off, unsigned len);
int  os88_clip_get_seg(unsigned seg, unsigned off, unsigned cap);
int  os88_clip_size(void);

unsigned os88_mem_claim(int kb);
unsigned os88_mem_claim_p(unsigned paras);
int      os88_mem_free(unsigned seg);
int      os88_mem_movable(unsigned seg, int on);
void     os88_onmove(unsigned was, unsigned now);
unsigned os88_mem_largest_kb(void);
int  os88_peek(unsigned seg, unsigned off);
void os88_poke(unsigned seg, unsigned off, int value);
unsigned os88_file_read_seg(const char *name, unsigned seg, unsigned cap);
int  os88_file_dlg(int mode, void *win, const char *defname);

void os88_memset(void *p, int c, unsigned n);
void os88_memcpy(void *dst, const void *src, unsigned n);
unsigned os88_strlen(const char *s);
void os88_strcpy(char *dst, const char *src, unsigned cap);
char *os88_utoa(unsigned v, char *dst6);


/* THE EXCLUSIVE BRACKET (SPEC.md 53, C64-SPEC 9.12) - the four os88_fsx_*
 * thunks, behind `%define CC_HAS_FSX` on the target and unconditional here,
 * as apps/apple2/hosttest/os88.h has them. c64uitest.c models them: caps
 * answers a mask the test chooses, run CALLS the entry, and mode fills the
 * block and hands back a framebuffer the test reads. */
int  os88_fsx_caps(void *win, int *kind);
int  os88_fsx_run(void (*entry)(void), void *win, int flags);
int  os88_fsx_mode(int id, void *fsi);
int  os88_fsx_wait(int kind);
#define OS88_FSXM_VGA13  6
#define OS88_FSXW_TICK  0
#define OS88_FSI_SEG    0
#define OS88_FSI_W      2
#define OS88_FSI_H      4
#define OS88_FSI_STRIDE 6
#define OS88_FSI_BPP    9
#define OS88_FSI_MODE   14
#define OS88_FSI_SIZE   16

#endif
