/* ============================================================================
 * os8088 - apps/cc/os88.h
 *
 * The C-callable surface of the os8088 API (SPEC.md 73). One header, included
 * by exactly one .c file, which becomes one .o88 package.
 *
 * WHAT THIS FILE IS. apps/os88api.inc is the SDK for an assembly package: it
 * publishes 130-odd jump-table slots, each with a REGISTER contract. C does
 * not have register contracts - it has a cdecl stack frame - so every slot a
 * C package can reach has a hand-written bridge in apps/cc/os88thunk.asm and
 * a prototype here. os88api.inc stays the authority on what each slot DOES,
 * on what it costs and on when it may be called; this file is the shape it
 * takes in C, and every prototype below carries the section that owns it so
 * the two are one document.
 *
 * The build is `.c -> smlrcc -> tools/cc8086.py -> nasm -f bin -> os88pkg.py`
 * and it is written out in apps/cc/Makefile.inc. A C package is a .c file
 * plus a ten-line .asm shim; apps/cc/ccsmoke.c and apps/cc/ccsmoke.asm are
 * the worked example of both, and are built by `make cc-smoke`.
 *
 * ---------------------------------------------------------------------------
 * THE FOUR RULES A C AUTHOR CANNOT SEE (SPEC.md 73.5, 73.5.1, 73.7, 73.8)
 * ---------------------------------------------------------------------------
 *
 * 1. TAKING THE ADDRESS OF AN AUTOMATIC IS A BUILD FAILURE, and it has to be,
 *    because it is silently wrong. SS is LOW_SEG and DS is your package's
 *    segment, always and on every task (SPEC.md 1, 2.1): `[bp+N]` reads the
 *    stack correctly, but the ADDRESS `&x` is a bare 16-bit offset that every
 *    later dereference resolves through DS. The program writes to the stack
 *    and reads out of its own image. tools/cc8086.py refuses every
 *    bp-relative `lea` by name and there is no flag that permits it.
 *
 *        static char line[80];       ok - DS-relative, &line is a real address
 *        void f(void) { char t[80]; g(t); }      REFUSED at build time
 *        void f(void) { char t[8]; t[0] = 1; }   ok - never addressed
 *        void f(void) { char t[8]; t[i] = 1; }   REFUSED - a variable index
 *                                                is an address
 *
 *    It also catches a local struct passed or assigned BY VALUE, which the
 *    compiler implements as an address and a copy, with nothing in the C that
 *    looks like a pointer. Pass and return struct POINTERS to statics, which
 *    is what every prototype below that takes a struct does.
 *
 *    AND IT CATCHES AN OUT-PARAMETER, which is the one that surprises people
 *    and is worth reading twice, because half the calls below are out-
 *    parameters. This is refused - the struct is an automatic, so its address
 *    is a stack offset:
 *
 *        void paint(void *w) { struct os88_pt org;
 *                              os88_wm_content(w, &org); }
 *
 *    and this is the fix, which reads the same and is what apps/cc/ccsmoke.c
 *    does:
 *
 *        void paint(void *w) { static struct os88_pt org;
 *                              os88_wm_content(w, &org); }
 *
 *    A `static` declared inside a function reads correctly and is the idiom.
 *    Two things it costs you, because nothing will remind you: it is not
 *    re-entrant (your worker and your callbacks share it, and they pre-empt
 *    each other), and it is spent against the 63.5KB ceiling rather than
 *    against the stack.
 *
 * 2. ES BELONGS TO THE KERNEL. Every callback is entered with ES = KERNEL_SEG
 *    (SPEC.md 20.1) because the two things the kernel hands you - the window
 *    record and the file dialog's name - live there. Compiled C never loads
 *    ES, so a `rep movsb` the compiler emitted would write into the KERNEL,
 *    not into your buffer: tools/cc8086.py refuses movs/stos/scas/cmps
 *    outright. You never need them - os88_memcpy() and friends below are
 *    hand-written DS-only loops - and you never read the window record
 *    directly either: os88_win_w() and its siblings do the `es:` override for
 *    you and are correct in any context, because they load KERNEL_SEG
 *    themselves rather than trusting the ES they were entered with.
 *
 * 3. THE STACK IS TINY AND IS NOT GROWABLE. The UI task has 512 bytes total
 *    with a measured 246 already spent under load, and a worker has at most
 *    384 with a measured 150 (SPEC.md 2.1, 73.8). tools/cc8086.py prints every
 *    function's frame size on every build and fails on any frame over 96
 *    bytes (CC_FRAME_MAX). Rule 1 is most of what keeps this true: a buffer
 *    that cannot be addressed on the stack was never going to be on it.
 *
 * 4. THERE IS NO 32-BIT INTEGER, AND `float` IS POISONED. `long` does not
 *    exist in 16-bit mode. `float` is worse than absent - SmallerC compiles
 *    it and it is silently TWO BYTES - so all three keywords are #defined
 *    below to an identifier that cannot parse, and the compiler names it:
 *
 *      Unexpected token OS88_ERROR_float_is_only_2_bytes_here__use_scaled_int
 *
 *    Where the kernel answers with 32 bits (a file size, free space) this
 *    header either splits it into two words you are given both of, or does
 *    the arithmetic in assembly and answers in KB. See os88_file_read() and
 *    os88_disk_free_kb().
 *
 * ---------------------------------------------------------------------------
 * PERFORMANCE (PERFORMANCE.md; SPEC.md 73.11)
 * ---------------------------------------------------------------------------
 * The numbers do not change because the source language did. Any gfx_* call
 * is ~756 us on the target 4.77 MHz 8088 whoever makes it, one of these
 * thunks adds an OSAPI far call at 46.7 us plus a near call at 11, one 8x8
 * glyph cell is ~900 us and a 78-cell row of text is ~71 ms. A redraw is
 * priced by how many primitive calls it makes, not by how many pixels it
 * covers - so the C is free to be three to five times slower than assembly
 * INSIDE the loop and must not add a single call to it. Anything that
 * touches pixels or cells per iteration belongs in hand-written assembly
 * that C calls once (SPEC.md 6.3/6.5: a whole row of proportional
 * glyphs is composed into a 1bpp band in your own RAM and emitted with ONE
 * os88_gfx_blit1, because lettering it a glyph at a time is 79 ms of pure
 * call floor).
 *
 * ---------------------------------------------------------------------------
 * WHAT IS NOT WRAPPED, AND WHY (the full list, so nobody has to grep)
 * ---------------------------------------------------------------------------
 *   OSAPI_SND_FM / SND_STREAM / SND_PLAY  a sound DRIVER's verb interface and
 *     a clip player that freezes the desktop for its length; multi-verb
 *     register protocols that would read as a soup of ints in C. Write a
 *     sound app in assembly (apps/tracker is the reference).
 *   OSAPI_XMEM_*                          every argument and answer is a
 *     32-bit linear base, and there is no 32-bit type here (rule 4). The one
 *     part of the API that C genuinely cannot hold - OSAPI_XMEM_SEL included,
 *     whose input is the same base.
 *   OSAPI_MEM_CODESEL                     the selector to FAR CALL code in a
 *     claim (KERN-MEGA-PLAN 12.2). C cannot far-call through a selector it
 *     holds, and the one C path that far-calls into a claim - the overlay
 *     (SPEC.md 73.14) - is crt0's, which converts with OS88_CODESEL. Listed
 *     rather than wrapped; a thunk is a dozen lines if a C caller appears.
 *   OSAPI_GFX_LSTEP / LSTEPV              RETIRED - a stock kernel carries the
 *     cells and no body and answers CF=1 (SPEC.md 5.12.6). The resumable walk
 *     is apps/os88gfx.inc's `GFXE_WALK` now, which is NASM and so out of C's
 *     reach; a C package that wants one writes the recurrence itself and
 *     commits with os88_gfx_points(). OSAPI_GFX_LINIT was the third and its
 *     CELL HAS BEEN REUSED - 0x0300 is OSAPI_DSK_CACHE now (SPEC.md 18.95.8),
 *     which is safe precisely because a retired cell answers CF=1 and every
 *     caller of one has to test CF.
 *   OSAPI_DSK_CACHE                       commands the kernel's directory
 *     read-ahead window to a width, for a program about to claim the whole
 *     arena. No C package does that - DOS.O88 is NASM - so it is listed
 *     rather than wrapped; adding it is a thunk of a dozen lines.
 *   OSAPI_SYS_SNAPSHOT / CLAIM_SNAPSHOT / SYS_KB   buffer layouts that the
 *     kernel renumbers; for the Task Manager, not for applications.
 *   OSAPI_VOL_* / OSAPI_FS_* / OSAPI_DRV_CFG / OSAPI_FILE_*_SYS   fenced on
 *     the caller being a loaded DRIVER (SPEC.md 51.7); a package gets CF=1.
 *   OSAPI_WM_ONSIZE                       it must ANSWER in CX/DX with a size
 *     it will accept, and a C function has one return value. Write the
 *     negotiator in the shim's assembly if you need one.
 *   OSAPI_REBOOT, OSAPI_FILE_GOTO_Q, OSAPI_VOL_AT,
 *   OSAPI_FONT_GLYPHS, OSAPI_WM_BAND      omitted for surface, not for
 *     danger. Adding one is a thunk of a dozen lines in os88thunk.asm.
 *     (OSAPI_FILE_GOTO_QM, GOTO_Q's instance-marking twin, is wrapped as
 *     os88_file_goto_q_mark(): SPEC.md 74.1 says why the plain one was not
 *     enough for a program whose working folder changes on every call.
 *     OSAPI_WM_PREFER was on this list - its argument is a 12-byte TABLE
 *     that has to outlive the call - until the extended-desktop audit found
 *     C64, PaccMan and RunCPM sized once off the primary and never refitted
 *     on a shorter display: it is os88_wm_prefer(), with the table a
 *     static. OSAPI_FILE_READ_AT was on this list until a package wanted
 *     to read a file's HEADER and decide from it before reading the rest,
 *     which os88_file_read() cannot express - it is os88_file_read_at().)
 *
 * The count: 107 of the 165 slots apps/os88api.inc publishes, plus six
 * window-record accessors and seven runtime helpers that are not slots at all -
 * 136 C entry points, and every one of them is in apps/cc/os88thunk.asm -
 * FOUR OF THEM ONLY IF THE SHIM SAYS SO. The four fsx_* thunks are behind
 * `%define CC_HAS_FSX` (the gate list below), so a package without it has
 * four prototypes with no bodies. And a package ASSEMBLES ONLY THE ENTRY
 * POINTS ITS C CALLS (SPEC.md 73.9.1): ccsmoke carries 13 of the 136, so an
 * unused prototype here costs nothing and neither does an unused thunk. The
 * recipe below counts the FILE, which holds all of them.
 *
 * How those three are counted, so the next person does not have to guess:
 *   164  `%define OSAPI_<NAME> KERNEL_SEG:0x...` lines in apps/os88api.inc.
 *        OSAPI_FIND_SZ is an `equ`, not a slot, and is not one of them.
 *   105  those names that appear in apps/cc/os88thunk.asm, in code rather
 *        than in a comment - a macro invocation names its slot as an
 *        argument, so a plain grep finds them all. Four of the 105 are
 *        inside the `%ifdef CC_HAS_FSX` block: a grep sees them, and a
 *        package that has not set the define does not assemble them, which
 *        is why the paragraph above gives 101 as the other number.
 *   133  distinct `_os88_*` entry points defined in that same file, whether
 *        written out or generated by one of the CC_T_* macros. It is not
 *        105 + 12: some slots have two entry points (the _seg forms), and
 *        the callbacks a package DEFINES - os88_main, os88_paint and the
 *        rest - are not entry points into the API and are not counted.
 *
 * THOSE THREE ARE RE-COUNTED, NOT INCREMENTED. They read 96/149/117 until
 * PACCMAN (SPEC.md 91) added os88_gfx_blitp() and os88_wm_display(), and the
 * recipe above then answered 99/155/127; the merge that brought PACCMAN and
 * THE WIRE onto the integration branch beside its own five new slots answers
 * 101/160/129, APPLE2's four gated fsx thunks (SPEC.md 53) take the file to
 * 105/160/133, and this cycle's four slots - PKG_REHOME, GFX_POINTS, CUR_BUSY
 * and WM_MINIMIZE, none of them wrapped - take it to 105/164/133, and the
 * extended-desktop round's os88_wm_prefer() (a slot) and os88_fsx_pick() (a
 * helper over OSAPI_FSX_CAPS, inside the CC_HAS_FSX block) to 106/164/135,
 * and OSAPI_WM_DORIGIN with os88_wm_dorigin() (SPEC.md 39.16.4.3) to
 * 107/165/136.
 * Run the
 * recipe when you touch this file; do not add one to what is written here.
 * ==========================================================================*/

#ifndef OS88_H
#define OS88_H

/* --- the poison (SPEC.md 73.7) -------------------------------------------
 * These three are the only #defines here that are not a constant. They are
 * spelled as an error message because the compiler prints the token it could
 * not parse, so the diagnostic explains itself at the line that caused it.
 *
 * `float` is the dangerous one: it PARSES under SmallerC and is two bytes
 * wide, so a program that declares one, assigns to it and compares it builds
 * and runs and is wrong about every value it ever held. Arithmetic on it
 * calls ___addsf3, which tools/cc8086.py refuses - but the declare-and-
 * compare program never reaches the arithmetic, so the refusal has to be
 * here, at the keyword.
 *
 * Consequence: do not #include SmallerC's own headers. This one is the whole
 * library a package gets, and it needs none of theirs. */
#define float  OS88_ERROR_float_is_only_2_bytes_here__use_scaled_int
#define double OS88_ERROR_double_does_not_exist_here__use_scaled_int
#define long   OS88_ERROR_no_32_bit_int_in_16_bit_mode__use_two_words

/* --- the shapes the API answers in ---------------------------------------
 * Every one of these is passed and returned BY POINTER, never by value: a
 * struct passed by value is copied through an address of an automatic, which
 * is rule 1 (SPEC.md 73.5). Point them at statics. */

struct os88_pt   { int x, y; };
struct os88_size { int w, h; };
struct os88_rect { int x1, y1, x2, y2; };        /* inclusive, like the API */

struct os88_mouse {                              /* OSAPI_MOUSE, SPEC.md 9 */
    int x, y;
    int btn;                                     /* bit 0 = left button down */
};

struct os88_video {                              /* OSAPI_VIDEO, SPEC.md 39.2 */
    int w, h;                                    /* the screen you ACTUALLY got */
    int dock_top;                                /* first row the dock owns:
                                                  * the desktop is OS88_MBAR_H
                                                  * .. dock_top-1 */
    int kind;                                    /* OS88_VID_VGA / HERC / CGA
                                                  * / EGA - but ask BPP, not
                                                  * this (SPEC.md 39.24) */
    int bpp;                                     /* 4 or 1 - and 8 or 16 on a
                                                  * packed VESA display (SPEC.md
                                                  * 120.5): colour is >= 4,
                                                  * never == 4. os88_gfx_pen */
};

struct os88_find {                               /* OSAPI_FILE_FIND, 19.7.1 */
    char name[13];                               /* NUL-terminated 8.3 */
    unsigned char attr;                          /* the raw FAT attribute */
    unsigned type;                               /* OS88_FT_* - read the note */
    unsigned clus;                               /* first cluster (a folder's
                                                  * is what os88_file_goto
                                                  * takes) */
    unsigned size_lo, size_hi;                   /* 32 bits, as two words */
    unsigned rsvd;
};

struct os88_place {                              /* where your instance stands */
    unsigned clus;                               /* 0 = the volume root;
                                                  * 0xFFFF = a FAT32 folder
                                                  * this word cannot name
                                                  * (SPEC.md 19.12.8) */
    int vol;                                     /* 0 = A: */
};

/* struct os88_fplace - a place in 32 bits, for os88_file_place() (SPEC.md
 * 19.12.8). Only kern_mega has FAT32; everywhere else os88_file_place()
 * answers -1 with os88_ferr() == 1, and struct os88_place is complete. */
struct os88_fplace {
    unsigned clus_lo, clus_hi;                   /* 0:0 = the volume root */
    int vol;                                     /* 0 = A: */
};
#define OS88_FIND_FAR  2      /* struct os88_find's rsvd bit: clus is 0xFFFF
                               * because the cluster needs 32 bits - ask
                               * os88_file_place(OS88_FPL_STAT, ...) */
#define OS88_FPL_HERE    0    /* os88_file_place's verbs: fill p */
#define OS88_FPL_GOTO    1    /* ...stand at p, a listing (a remount) */
#define OS88_FPL_GOTO_Q  2    /* ...stand at p quietly */
#define OS88_FPL_GOTO_QM 3    /* ...quietly, and the instance moves too */
#define OS88_FPL_ARG     4    /* ...fill p with the launch document's folder */
#define OS88_FPL_STAT    5    /* ...fill p's cluster with name's first one */

/* An app menu set (SPEC.md 12.2 - the AM_ and AMENU_ offsets in
 * apps/os88api.inc). The
 * layout is the kernel's, field for field, which is why `oncmd` is here at
 * all: LEAVE IT ZERO. os88_menu_set() writes the address of the runtime's
 * command trampoline into it, because a C program cannot name an assembly
 * label. That also means the set must be WRITABLE - declare it without
 * `const`, or it lands in .rodata and the patch is silent nonsense.
 *
 * The array is a fixed OS88_MENU_MAX because C has no flexible member here;
 * the unused entries cost six bytes each in .data (SPEC.md 73.9: bss is
 * cheap, .data is paid for twice). Declare fewer menus by declaring your own
 * struct with the same first three fields and a shorter array, and cast. */
#define OS88_MENU_MAX  5                         /* = MENU_APPMAX */
struct os88_menu {
    const char *title;                           /* the bar cell's text */
    const char **items;                          /* NUL item strings; an item
                                                  * beginning with OS88_MENU_DIS
                                                  * is drawn disabled (47) */
    int nitems;
};
struct os88_menuset {
    const char *name;                            /* your name in the bar */
    int oncmd;                                   /* LEAVE 0 - the runtime's */
    int nmenus;
    struct os88_menu menu[OS88_MENU_MAX];
};

/* The layouts above are the kernel's, not this header's opinion of them, so
 * the header checks itself: a mismatch is an "Array dimension less than 1"
 * at the line below rather than a package that reads a menu set at the wrong
 * stride. TYPEDEFS, so they cost nothing: SmallerC checks a typedef's
 * dimension exactly as it checks an object's, and emits no storage for it -
 * they were `static char` once, a byte of bss each in every C package. */
typedef char os88__sz_menu[sizeof(struct os88_menu)    ==  6 ? 1 : -1];
typedef char os88__sz_mset[sizeof(struct os88_menuset) == 36 ? 1 : -1];
typedef char os88__sz_find[sizeof(struct os88_find)    == 24 ? 1 : -1];

/* --- constants, mirrored from apps/os88api.inc ---------------------------
 * Mirrored, which means they are two copies of one fact: if a value here ever
 * disagrees with os88api.inc, os88api.inc is right. */

#define OS88_MBAR_H   20                         /* menu bar height, px */
#define OS88_TITLE_H  18                         /* window title bar height */
#define OS88_WMIN_W   96                         /* smallest frame a resize */
#define OS88_WMIN_H   64                         /* can leave */

#define OS88_BLACK     0                         /* the 16 EGA indices */
#define OS88_BLUE      1
#define OS88_GREEN     2
#define OS88_CYAN      3
#define OS88_RED       4
#define OS88_MAGENTA   5
#define OS88_BROWN     6
#define OS88_LGRAY     7                         /* DECORATION grey */
#define OS88_DGRAY     8                         /* the disabled pen - but set
                                                  * it with os88_gfx_pen(), not
                                                  * os88_set_color(): a greyed
                                                  * control is this colour AND
                                                  * a flag, and on the two 1bpp
                                                  * adapters the flag is the
                                                  * whole difference (47) */
#define OS88_LBLUE     9
#define OS88_LGREEN   10
#define OS88_LCYAN    11
#define OS88_LRED     12
#define OS88_LMAGENTA 13
#define OS88_YELLOW   14
#define OS88_WHITE    15

#define OS88_VID_VGA   0                         /* struct os88_video.kind */
#define OS88_VID_HERC  1
#define OS88_VID_CGA   2
#define OS88_VID_EGA   3                         /* 640x350x16 - VGA's planar
                                                  * path, so test .bpp >= 4
                                                  * for "colour", never this */
#define OS88_VID_VESA  4                         /* a packed 8/16bpp VESA desktop
                                                  * (SPEC.md 120.5): .bpp is 8/16 */
#define OS88_VID_MCGA  5                         /* 640x480 MONO, mode 11h (SPEC.md
                                                  * 39.35): .bpp is 1 */

#define OS88_CPU_8086  0                         /* os88_cpu() - the target */
#define OS88_CPU_286   1
#define OS88_CPU_386   2

#define OS88_CUR_ARROW 0                         /* os88_wm_cursor() */
#define OS88_CUR_CROSS 1

#define OS88_WHEEL_STEPS 3                       /* = WHEEL_STEPS: the LINES
                                                  * one wheel notch scrolls
                                                  * (SPEC.md 13.18.2) */

/* os88_file_dlg()'s mode, and os88_onfile()'s first argument.
 *
 * These are two separate one-line comments and not one two-line comment: as a
 * two-line one the `/*` opened after OS88_FDLG_OPEN's value and did not close
 * until the end of the next line, which ate the OS88_FDLG_SAVE line whole. The
 * preprocessor is happy, the header still compiles, and the only symptom is
 * that OS88_FDLG_SAVE does not exist - so the first package to open a SAVE
 * dialog fails to build for a reason nothing in it explains. */
#define OS88_FDLG_OPEN 0
#define OS88_FDLG_SAVE 1

#define OS88_MENU_DIS  1                         /* first byte of an item
                                                  * string = drawn disabled */

/* OSAPI_FILE_FIND's type word. TYPE 1 IS NOT "A FILE": it is a file the
 * LOADER would accept (*.O88), so a walk that copies type 1 copies the
 * programs and skips the documents. Ask `type < OS88_FT_DIR` for a file. */
#define OS88_FT_FILE   0
#define OS88_FT_PKG    1
#define OS88_FT_DIR    2
#define OS88_FT_UP     3

#define OS88_FERR_OK      0                      /* os88_ferr(), SPEC.md 18.4 */
#define OS88_FERR_NODISK  1
#define OS88_FERR_IO      2
#define OS88_FERR_NAME    3
#define OS88_FERR_NOENT   4
#define OS88_FERR_EXIST   5
#define OS88_FERR_FULL    6
#define OS88_FERR_DIRFULL 7
#define OS88_FERR_PROT    8
#define OS88_FERR_WPROT   9
#define OS88_FERR_BIG    10

/* ==========================================================================
 * THE FUNCTIONS YOUR PACKAGE DEFINES (SPEC.md 73.4)
 *
 * The kernel reaches a package by far-calling its dispatcher with BP = a near
 * offset, and the callback contracts pass their arguments in REGISTERS and
 * expect registers back. So none of these is ever the dispatch target: each
 * has a hand-written trampoline in apps/cc/crt0.asm that saves the registers
 * the kernel wants preserved, clears DF, pushes the arguments right to left,
 * calls you, and cleans up.
 *
 * A trampoline is assembled ONLY if the package's .asm shim asks for it, and
 * that is how "I have no key handler" is said. The two halves cannot drift:
 * a %define with no C function is an nasm external-reference error naming the
 * function, and a C function with no %define is code the kernel never calls.
 *
 *   always            void *os88_main(void);
 *                     void  os88_paint(void *win);
 *   CC_HAS_ONKEY      void  os88_onkey(int ascii, int scan, void *win);
 *   CC_HAS_ONCLICK    void  os88_onclick(int x, int y, void *win);
 *   CC_HAS_ONMOUSEUP  void  os88_onmouseup(int x, int y, void *win);
 *   CC_HAS_ONRESIZE   void  os88_onresize(int w, int h, void *win);
 *   CC_HAS_MENUS      void  os88_oncmd(int item, int menu, void *win);
 *   CC_HAS_ABOUT      void  os88_about(void *win);
 *   CC_HAS_FDLG       void  os88_onfile(int mode, const char *name,
 *                                       unsigned size_lo, unsigned size_hi,
 *                                       void *win);
 *   CC_HAS_WORKER     void  os88_worker(void *win);
 *   CC_HAS_ONTIMER    void  os88_ontimer(void *win);      (13.9 - see below)
 *   CC_HAS_ONWAKE     void  os88_onwake(void *win);       (74.1 - see below)
 *   CC_HAS_ONCLOSE    int   os88_onclose(void *win);      (75.1 - see below)
 *   CC_HAS_ONWHEEL    void  os88_onwheel(int notches, void *win);
 *                                                         (13.18 - see below)
 *
 * ...AND ONE OF THEM GATES THE OTHER DIRECTION, which is why it is listed
 * apart from the fourteen above rather than among them:
 *
 *   CC_HAS_FSX        no callback at all - it assembles the four
 *                     os88_fsx_*() THUNKS (SPEC.md 53, the exclusive
 *                     bracket). Every row above gates a callback the package
 *                     EXPORTS; this one gates calls the package MAKES, and
 *                     it exists because nasm has no dead-code elimination:
 *                     four thunks nothing references still cost every C
 *                     package that assembles os88thunk.asm 92 bytes of its
 *                     61,440, and ungated they took LOOM - the tightest
 *                     image in the tree - to 30 bytes of spare. The
 *                     prototypes below stay unconditional, because an
 *                     unreferenced prototype costs nothing; what a package
 *                     that calls one without the %define gets is nasm's
 *                     `binary output format does not support external
 *                     references` naming the symbol.
 * ========================================================================*/

/* os88_main - your entry point (SPEC.md 20.2, 21 step 8).
 * Runs on the UI task with the gfx lock NOT held, before your window exists
 * and before your instance is published. Create your window with
 * os88_wm_create() and return it; return 0 to abort the launch, which the
 * runtime turns into the CF the loader is owed.
 *
 * You MAY: os88_wm_create, os88_menu_set, os88_wm_flag, os88_mem_claim (this
 * is where an app sizes itself), the file slots, os88_arg_file. You may NOT draw, show your window or spawn your
 * worker - the loader shows the window for you, and os88_task_spawn refuses
 * because your instance is not published yet. */
void *os88_main(void);

/* os88_paint - W_PAINT (SPEC.md 11). The gfx lock is ALREADY HELD: draw
 * directly and never take it. Content only; the kernel drew the frame. The
 * window moves, so take the origin from os88_wm_content() every call. */
void os88_paint(void *win);

void os88_onkey(int ascii, int scan, void *win);
void os88_onclick(int x, int y, void *win);
void os88_onmouseup(int x, int y, void *win);
void os88_onresize(int w, int h, void *win);
void os88_oncmd(int item, int menu, void *win);
void os88_about(void *win);
void os88_onfile(int mode, const char *name,
                 unsigned size_lo, unsigned size_hi, void *win);

/* os88_ontimer - W_ONTIMER (SPEC.md 13.9), armed by os88_wm_timer() and
 * your class's ontimer slot (os88_t_ontimer). ONE-SHOT: it disarms itself before this
 * runs, so re-arm inside it for a repeat (a blinking caret) and do nothing
 * for a single shot. W_ONCLICK's environment exactly - UI task, gfx lock
 * HELD, billed to you - so it may draw. It fires while you are MINIMIZED
 * too; ask os88_wm_geom() if that matters. Needs `%define CC_HAS_ONTIMER`. */
void os88_ontimer(void *win);

/* os88_onwake - W_ONWAKE (SPEC.md 74.1), your class's onwake slot, and
 * posted by os88_wm_wake(). THE ONE CALLBACK THAT RUNS WITHOUT THE GFX LOCK:
 * on the UI task, billed to your instance, lock free. So it may call the file
 * slots (they are UI-task-only, and this IS the UI task), and it may take the
 * lock itself - os88_gfx_lock() ... os88_gfx_unlock() around a burst of
 * drawing you can put a number on - and it must not draw before it has.
 * Nothing arrives with it: it is a kick, at most one queued per window at a
 * time, and a stale one after your window's slot was reused is possible, so
 * be indifferent to being called with nothing to do. It is what lets a long
 * computation with I/O live on the UI task in slices, each re-posting the
 * next (RunCPM's Z80, SPEC.md 74). Needs CC_HAS_ONWAKE. */
void os88_onwake(void *win);

/* os88_onclose - THE CLOSE NEGOTIATOR (SPEC.md 75.1). The kernel asks before
 * it closes your window, through every door there is: the close box, the
 * app-name menu's Close, the dock tile's context menu. There is one door and
 * this is in front of it.
 *
 * ANSWER 1 to let the close happen - which is what a package with no unsaved
 * work says, and what a window with no negotiator says by default. ANSWER 0
 * to REFUSE it: nothing at all happens, your window is not even hidden, and
 * YOU NOW OWE THE USER A WAY OUT. Put up an alert (os88ui.inc's os88ui_ask,
 * OS88UI_ASAVE) and call os88_wm_close() when it is answered. A refusal with
 * nothing behind it is a window that cannot be closed, and real mode has no
 * way to take that back.
 *
 * It is os88_onclick()'s environment: the UI task, the gfx lock HELD, so it
 * may draw, may call the file slots, may raise an alert - and must not take
 * the lock and must not take long. It is never asked about itself while it is
 * running, so raising a dialog from inside one cannot recurse.
 *
 * Needs CC_HAS_ONCLOSE, and os88_t_onclose in your class's onclose slot. */
int os88_onclose(void *win);

/* os88_onwheel - the mouse WHEEL (SPEC.md 13.18), installed by
 * your class's onwheel slot. `notches` is SIGNED and POSITIVE TOWARD THE USER: scroll
 * the view DOWN, the top row increasing. It is os88_onkey()'s environment
 * exactly - the UI task, the gfx lock HELD, billed to you - and it reaches the
 * window a KEY would reach (the front one), WHEREVER THE POINTER IS; ask
 * os88_mouse() if your window has more than one thing that scrolls and you
 * want the one under it.
 *
 * ONE CALL, HOWEVER MANY NOTCHES: the turns since the UI task last ran
 * arrive SUMMED, so move the view by notches * OS88_WHEEL_STEPS lines in ONE
 * move and repaint once (SPEC.md 10.4) - take the path your scroll bar's
 * arrow already takes, with the count in hand, never a loop of single steps.
 * A turn against an end must draw NOTHING: clamp first and return when the
 * position did not change. kern_small has no wheel and never calls it, so a
 * package needs no branch for that machine. Needs CC_HAS_ONWHEEL. */
void os88_onwheel(int notches, void *win);

/* os88_worker - your one background task (SPEC.md 20.6), started by
 * os88_task_spawn() from a callback. IT MUST NEVER RETURN: call
 * os88_task_alive(win) at least once per outer iteration - it never returns
 * once your close box is clicked - and os88_task_sleep() when idle. If you
 * return anyway the runtime parks you in an alive/sleep loop rather than let
 * a near `ret` jump into a random kernel offset, but that is a net, not a
 * contract. Your stack here is 384 bytes TOTAL, with the tick and mouse ISR
 * frames landing on it while you run. */
void os88_worker(void *win);

/* ==========================================================================
 * THE API
 * ========================================================================*/

/* --- drawing (SPEC.md 5) -------------------------------------------------
 * Coordinates are ABSOLUTE screen pixels and rectangles are INCLUSIVE. Every
 * one of these needs the gfx lock held; a window callback already holds it,
 * and a worker takes it with os88_gfx_lock() for a short burst and releases
 * it (20.6 rule 3 - a worker that computes under the lock wedges the machine
 * and no watchdog can break it). Each costs ~756 us on the target machine
 * whatever it draws, so the number of CALLS is the cost. */
void os88_gfx_lock(void);
void os88_gfx_unlock(void);
void os88_set_color(int colour);                 /* ONE global pen for the
                                                  * whole machine: set it in
                                                  * the same lock hold as the
                                                  * drawing it colours */
void os88_gfx_pixel(int x, int y);
void os88_gfx_points(const void *pts, int n);    /* SPEC.md 5.6.9: n records
                                                  * of two ints, x then y, in
                                                  * a static of yours. THE
                                                  * PLOT PRIMITIVE - one
                                                  * arrival for a whole set of
                                                  * pixels you computed, where
                                                  * os88_gfx_pixel is one far
                                                  * call EACH. A loop that
                                                  * plots more than two or
                                                  * three points wants this */
void os88_gfx_hline(int x1, int x2, int y);
void os88_gfx_vline(int x, int y1, int y2);
void os88_gfx_fill(int x1, int y1, int x2, int y2);
void os88_gfx_frame(int x1, int y1, int x2, int y2);
void os88_gfx_fill_gray(int x1, int y1, int x2, int y2);   /* 50% dither */
void os88_gfx_xor_rect(int x1, int y1, int x2, int y2);
void os88_gfx_xor_fill(int x1, int y1, int x2, int y2);

/* The 8 pattern bytes are yours and are SCREEN-aligned, so two rects that
 * abut tile seamlessly. A set bit is WHITE, bit 7 is leftmost. */
void os88_gfx_fill_pat(int x1, int y1, int x2, int y2, const void *pat8);

/* os88_gfx_pen - the DISABLED pen (SPEC.md 47). disabled != 0 gives CDGRAY
 * AND the [gfx_dis] flag, and the flag is the entire difference on the two
 * 1bpp adapters, where the colour alone rounds to solid black. Grey the whole
 * control - frame, box, icon and label - never just the caption. It lasts one
 * lock hold; put it back with os88_gfx_pen(0) when the control is drawn. */
void os88_gfx_pen(int disabled);

/* os88_gfx_scroll - move a rect's contents instead of redrawing them (5.5).
 * x1 and x2+1 must be multiples of 8. Returns 0 and leaves |dy| vacated rows
 * for you to repaint; returns -1 refused and nothing moved, so fall back to a
 * full repaint. A clip region that does not wholly contain the rect refuses. */
int os88_gfx_scroll(int x1, int y1, int x2, int y2, int dy);

/* os88_gfx_blit1 - ONE drawing call for a whole band you composed yourself
 * (SPEC.md 5.4.2, 6.3, 65.13). `bits` is a 1bpp band in your own segment in
 * the framebuffer's bit order (row-major, bit 7 leftmost, 1 = lit), `stride`
 * its bytes per row; x and w MUST both be multiples of 8; rows is 1..255; x
 * and y are signed. Returns -1 REFUSED and nothing drawn - a broken argument,
 * or a kern_small machine that carries the slot without the body - so TEST IT
 * and have a second path through os88_font_run().
 *
 * This is the call that makes proportional text affordable: the band arrives
 * in final screen polarity, no pen is read, and one of these replaces the
 * ~104 per-glyph calls a row of text would otherwise cost at 756 us each. */
int os88_gfx_blit1(const void *bits, int stride, int x, int y,
                   int w, int rows);

/* os88_gfx_blit1_seg - os88_gfx_blit1 with the band in a HEAP CLAIM, the way
 * os88_clip_put_seg is os88_clip_put's: `seg:off` is the band's first byte. A
 * cache of 1bpp pictures (PageDesk's page thumbnails) lives in a claim and is
 * drawn from it, with no copy into the package's own segment. */
int os88_gfx_blit1_seg(unsigned seg, unsigned off, int stride, int x, int y,
                       int w, int rows);

/* os88_gfx_blit4 - the same idea for a 4bpp image: two pixels per byte, high
 * nibble leftmost. Coalesces equal-coloured runs into horizontal lines. */
void os88_gfx_blit4(const void *pix, int stride, int x, int y, int w, int h);

/* os88_gfx_blitp - a band you already composed AS THE CARD WANTS IT: four
 * bitplanes, one rep movsb a plane a row, and nothing worked out on the way
 * (SPEC.md 5.4.3). `planes` points at plane 0's first row, `plane_step` is the
 * distance to plane 1, `stride` the bytes per row inside one; x must be a
 * MULTIPLE OF 8 (free for a window - snapped by default, its content origin
 * is on one), w is in pixels. Returns 0 taken, -1 REFUSED.
 *
 * IT REFUSES MORE THAN IT ACCEPTS, so TEST THE ANSWER and keep the second
 * path: a 1bpp adapter, an unaligned x, a block off the screen, a REAL armed
 * clip region, a straddle of two displays, and a kern_small kernel each refuse
 * and draw nothing. os88_gfx_blit4() is the fallback for all six and takes the
 * same packed bytes these planes were built from.
 *
 * PLANE_STEP | 0x8000 IS A PROBE (SPEC.md 5.4.3.2): the refusals are decided
 * against the rect alone, `planes` and `stride` are not read, and no pixel is
 * written - so "would a band here be taken?" can be asked BEFORE composing
 * anything. A refused probe changes nothing; ask again next repaint. */
#define OS88_BLITP_PROBE 0x8000
int os88_gfx_blitp(const void *planes, int plane_step, int stride,
                   int x, int y, int w, int rows);

/* --- text (SPEC.md 6) ----------------------------------------------------
 * The kernel's 8x8 face. One glyph cell is ~900 us and a 78-cell row is
 * ~71 ms, so a row of text is not a free thing to repaint.
 *
 * os88_font_run() below is the one you want. The two _xparent calls are
 * TRANSPARENT - they leave whatever is underneath - so a caller that fills a
 * rect and then letters it has written every one of those pixels twice, with
 * a visible gap between the two passes on the machine this OS is for
 * (SPEC.md 6.6; PERFORMANCE.md Part 1's double-draw flash). The name is the
 * point: choosing transparent should be something you typed. */
void os88_font_char_xparent(int x, int y, int ch);
void os88_font_str_xparent(int x, int y, const char *s);
int  os88_font_width(const char *s);             /* pixels */

/* os88_font_run - the cells' background AND their glyphs in one pass (6.1),
 * which is the erase-then-letter pair every text element writes by hand.
 * Prefer it: it cannot produce the clip-granularity failure that a wide erase
 * followed by glyphs can (11.3), and on a 1bpp adapter with x a multiple of 8
 * a cell row becomes a single store. */
void os88_font_run(int x, int y, const char *s, int ink, int paper);

/* --- your window (SPEC.md 11) --------------------------------------------- */

/* THE WINDOW CLASS (SPEC.md 11.104) - every handler your window has, and the
 * flags it is born with, in ONE static declaration you hand os88_wm_create().
 * The kernel reads it at every dispatch, so it must OUTLIVE the window (a
 * static, never an automatic - and a C rule besides) and a write to one of
 * its slots changes that handler from the next event on.
 *
 * Each slot is a TRAMPOLINE, os88_t_<callback>, crt0.asm's register-to-C
 * bridge for the function of the same name above - or 0 for "no handler".
 * A trampoline exists only when the shim's CC_HAS_<CALLBACK> asked for it, so
 * naming one it did not is nasm's undefined-symbol error naming it: the two
 * halves still cannot drift. `len` is always OS88_CLASS_LEN (the whole
 * struct); `style` is OS88_WF_* bits.
 *
 *   static struct os88_class my_cls = {
 *       OS88_CLASS_LEN, OS88_WF_SIZABLE | OS88_WF_OWNBG,
 *       os88_t_paint, os88_t_onkey, os88_t_onclick, os88_t_about,
 *       0, 0, 0, 0, 0, 0, 0, 0, 0 };
 *
 * The last three slots are kern_big's alone: kern_small has no timer, no drag
 * tracking and no wheel and simply never calls them (os88_wm_timer() still
 * answers -1 there, which is the test to make). */
struct os88_class {
    unsigned len;                   /* OS88_CLASS_LEN */
    unsigned style;                 /* OS88_WF_*: the window is BORN so */
    void (*paint)(void);            /* os88_t_paint, always */
    void (*onkey)(void);            /* os88_t_onkey      - CC_HAS_ONKEY */
    void (*onclick)(void);          /* os88_t_onclick    - CC_HAS_ONCLICK */
    void (*about)(void);            /* os88_t_about      - CC_HAS_ABOUT (12.2) */
    void (*onwake)(void);           /* os88_t_onwake     - CC_HAS_ONWAKE */
    void (*onclose)(void);          /* os88_t_onclose    - CC_HAS_ONCLOSE */
    void (*onmouseup)(void);        /* os88_t_onmouseup  - CC_HAS_ONMOUSEUP */
    void (*onresize)(void);         /* os88_t_onresize   - CC_HAS_ONRESIZE */
    void (*onrclick)(void);         /* (no C trampoline yet: 0) */
    void (*onsize)(void);           /* (no C trampoline yet: 0) */
    void (*ontimer)(void);          /* os88_t_ontimer    - CC_HAS_ONTIMER */
    void (*ondrag)(void);           /* (no C trampoline yet: 0) */
    void (*onwheel)(void);          /* os88_t_onwheel    - CC_HAS_ONWHEEL */
};
#define OS88_CLASS_LEN 30           /* = sizeof(struct os88_class) */
void os88_t_paint(void);            /* the trampolines, by the names a class */
void os88_t_onkey(void);            /* writes - NEVER call one: each takes */
void os88_t_onclick(void);          /* its arguments in the kernel's */
void os88_t_about(void);            /* registers, not on the stack */
void os88_t_onwake(void);
void os88_t_onclose(void);
void os88_t_onmouseup(void);
void os88_t_onresize(void);
void os88_t_ontimer(void);
void os88_t_onwheel(void);

/* The style word's bits (= os88api.inc's WF_*) and, for os88_wm_flag(), the
 * same bits by NUMBER (WFB_*). */
#define OS88_WF_SIZABLE 0x0004      /* resizable: lay out from the LIVE geometry
                                     * every paint (11.1) */
#define OS88_WF_NOSNAP  0x0010      /* do NOT keep my content origin on a
                                     * multiple of 8 - snapped is the default
                                     * (11.94) */
#define OS88_WF_SAVEU   0x0020      /* a PROMISE: my content does not change
                                     * while I am not drawing (11.96.1) */
#define OS88_WF_OWNBG   0x0040      /* I paint every pixel, skip the kernel's
                                     * white fill (11.90.1) */
#define OS88_WF_KEEPH   0x0080      /* my layout is FIXED: hang me over the
                                     * dock rather than shorten me (11.93) */
#define OS88_WF_QUIET   0x1000      /* while I am up, an idle screen BLANKS
                                     * rather than animates (79.10) */
#define OS88_WF_1BPP    0x2000      /* my content is two colours (11.96.17) */
#define OS88_WF_NOANIM  0x4000      /* I do not zoom open (11.99.2.1) */
#define OS88_WFB_SIZABLE 2
#define OS88_WFB_NOSNAP  4
#define OS88_WFB_SAVEU   5
#define OS88_WFB_OWNBG   6
#define OS88_WFB_KEEPH   7
#define OS88_WFB_QUIET   12
#define OS88_WFB_1BPP    13

/* os88_wm_create - call it from os88_main() and return what it gives you.
 * The frame is authored against the 640x480 reference screen and clamped onto
 * the live one, so an oversized window is placed and clipped rather than
 * lost. The title string and the class must OUTLIVE the window: point them
 * at a literal or a static, never at a buffer you reuse. Returns 0 if the
 * window table is full, which os88_main() should return straight on as its
 * abort. */
void *os88_wm_create(int x, int y, int w, int h, const char *title,
                     struct os88_class *cls);

void os88_wm_show(void *win);
void os88_wm_hide(void *win);
void os88_wm_front(void *win);
void os88_wm_destroy(void *win);                 /* the RECORD, not the pixels
                                                  * - for a SECOND window you
                                                  * own; your own closes with
                                                  * the instance */

/* os88_wm_close - CLOSE YOUR OWN WINDOW, the way your close box does (SPEC.md
 * 75.2). This is what a File > Exit / File > Quit item wants, and it is not
 * os88_wm_destroy: destroy frees the RECORD and nobody repaints the dock, so
 * a package that destroys its own window and then parks leaves a dead tile on
 * the strip that answers no click. This goes through the kernel's own close
 * path - the negotiator retired, app_close_win, the dock repainted, the
 * instance and every claim freed.
 *
 * IT RETURNS, AND YOUR WINDOW GOES A MOMENT LATER: the close is deferred to
 * the next UI pass, because the kernel is about to free the very segment you
 * are standing in. So CALL IT AND RETURN - do not draw afterwards, do not
 * call it twice, do not assume when it lands. The gfx lock may be held or
 * not, which means a menu command may call it directly; the tidiest place is
 * still a callback that draws nothing after it, and os88_onwake() is that.
 * Your close negotiator is NOT asked again - this call IS the answer. */
void os88_wm_close(void *win);

void os88_wm_content(void *win, struct os88_pt *origin);   /* content origin */
int  os88_wm_geom(void *win, struct os88_size *sz);        /* content size;
                                                  * -1 = not visible. Prefer
                                                  * this to arithmetic on the
                                                  * frame - it is the same
                                                  * subtraction done once */
int  os88_wm_obscured(void *win);                /* 1 = covered or hidden */

/* os88_wm_display - os88_video(), but for the display THIS WINDOW IS ON
 * (SPEC.md 39.16.4). os88_video() answers about the primary and is right to;
 * on a two-card machine a window can be dragged onto the other display, and
 * then every fact taken from os88_video() is about a screen you are not on.
 * Ask this wherever the answer decides a layout or a drawing path, and ask it
 * again inside os88_onresize() - a drag across the seam fires that too. No
 * lock, any context, so a worker may ask it. `v->dock_top` is the first row
 * the dock owns on THAT display; the desktop row the slot also answers has no
 * field in the struct and is dropped. */
void os88_wm_display(void *win, struct os88_video *v);
/* os88_wm_dorigin - WHERE that display is: the top-left corner of the display
 * os88_wm_display() describes, in the same virtual coordinates as your
 * window's position (SPEC.md 39.16.4.3). (0, 0) on one display; on display 1
 * of an extended desktop it is not, so compare a desktop position with
 * o->x .. o->x + v->w - 1, never with 0 .. v->w - 1. */
void os88_wm_dorigin(void *win, struct os88_pt *o);
void os88_wm_title(void *win, const char *s);    /* redraws the caption strip
                                                  * and NOTHING else: 17 rows.
                                                  * The bytes must outlive it */
void os88_wm_flag(void *win, int bit, int on);  /* a style bit at RUN time:
                                                  * OS88_WFB_*, 0 clear /
                                                  * non-zero set (11.104.3).
                                                  * Withdrawing SAVEU drops
                                                  * the cache; a window is
                                                  * BORN with its class's
                                                  * style, so this is the
                                                  * change only */
void os88_wm_grow(void *win);                    /* a resizable window's own
                                                  * repaint must END with this
                                                  * - the white fill erased
                                                  * the grow box */
void os88_wm_resize(void *win, int w, int h);    /* lock held or not (11.1.2) */

/* os88_wm_minsize - "below this my layout stops working; do not cut me past
 * it, even to fit a screen" (11.100.2). w and h are the OUTER window, frame
 * included; 0, 0 withdraws it. It registers AND applies, so the place to call
 * it is right after os88_wm_create() in os88_main(); without one you get the
 * system floor. Every path that REDUCES a size honours it - the create-time
 * fit, an adapter change, a drag onto a smaller display, the grow box and
 * os88_wm_resize(). It is capped at the display's own extent, so it can never
 * cost you your title bar; what it CAN do is leave you hanging over the dock,
 * and content below the display's last row is drawn nowhere and takes no
 * clicks. Ask for what your layout needs, not for what you would like - and
 * read os88_wm_geom() after an os88_onresize() rather than assuming the box
 * you asked for is the box you got. */
void os88_wm_minsize(void *win, int w, int h);

/* os88_wm_prefer - "this is the frame I want on each adapter kind" (SPEC.md
 * 11.100.1): TABLE is six ints, (w, h) for a VGA, a Hercules and a CGA, and
 * a (0, 0) pair is "no preference there". The kernel applies it now and
 * again at every landing on another kind of display - a drag from a VGA onto
 * a 200-row CGA refits the window, which a template authored for 480 rows
 * never got (the extended-desktop audit's K3) - clamped by the display, so
 * a generous height is right: "as tall as it will give me". THE KERNEL
 * KEEPS THE OFFSET: the table must be a static that outlives the window
 * (rule 1). NULL withdraws it. Read os88_wm_geom() after an os88_onresize()
 * or in your paint rather than assuming. */
void os88_wm_prefer(void *win, const int *table);
void os88_wm_cursor(void *win, int shape);       /* OS88_CUR_*, over your
                                                  * content only (7.2) */

/* os88_wm_damage - called from inside your own os88_paint(). Returns 1 and
 * fills r with your whole content, or 0 and fills r with the part that
 * actually needs drawing - which may be EMPTY (x1 > x2), meaning draw
 * nothing. An empty rect is safe to hand any primitive. Requires
 * OS88_WF_OWNBG in your class's style: without it the kernel has already whitened your
 * content and the only correct answer is "whole" (11.90.2). */
int os88_wm_damage(void *win, struct os88_rect *r);

/* The clip region (SPEC.md 11.3) - what a background painter uses instead of
 * a visibility veto. Arm it under the lock and every drawing call you make is
 * cut to the part of YOUR content nothing is covering. It dies at your next
 * os88_gfx_unlock(), so it is one call per lock hold and there is nothing to
 * undo. clip_set returns -1 when not one pixel shows: draw nothing. */
int  os88_wm_clip_set(void *win);
void os88_wm_clip_clear(void);
int  os88_wm_clip_test(int x1, int y1, int x2, int y2);   /* 0 = drawable */

void *os88_wm_top(void);                         /* frontmost VISIBLE window:
                                                  * "do I have focus?" */
void *os88_menu_owner(void);                     /* who owns the bar, 0 =
                                                  * Locator: "am I the active
                                                  * APPLICATION?" - different
                                                  * from wm_top exactly when
                                                  * the user clicked the bare
                                                  * desktop (44.8) */

/* --- reading the window record (SPEC.md 11, 20.5) ------------------------
 * The record lives in KERNEL_SEG and C cannot write a segment override, so
 * these six do it. They load KERNEL_SEG themselves rather than trusting the
 * ES a callback was entered with, which makes them correct from a worker and
 * after any other call. Read-only by contract: change geometry with
 * os88_wm_resize(), never by writing the record. */
int os88_win_flags(void *win);
int os88_win_visible(void *win);                 /* flags bit 1 */
int os88_win_x(void *win);
int os88_win_y(void *win);
int os88_win_w(void *win);                       /* FRAME width, not content */
int os88_win_h(void *win);

/* --- menus and the app's own name (SPEC.md 12.2) -------------------------- */

/* os88_menu_set - register your set, from os88_main(), with the window
 * os88_wm_create() just returned. It WRITES set->oncmd (see the struct) and
 * needs CC_HAS_MENUS in the shim. Pass 0 to detach. Your commands arrive at
 * os88_oncmd() on the UI task under the gfx lock, exactly like a click: you
 * may draw and call the file slots, you must not take the lock, and the
 * kernel does not repaint for you afterwards. */
void os88_menu_set(void *win, struct os88_menuset *set);

/* 'About <Name>' above the 'Close' the kernel already puts in your name's
 * pull-down is your class's `about` slot: os88_t_about, with CC_HAS_ABOUT. */

/* os88_about_card - draw the STANDARD About card (SPEC.md 20.5.1.1): a white
 * card, a black frame and your lines centred in it, measured from the strings
 * and clamped to the live content box. `lines` is an array of `const char *`
 * ended by a 0 entry; an empty string is a blank line. Keep them short - the
 * card clamps to the content and a CGA's is the narrow one.
 *
 *   static const char *my_ab[] = { "Thing for os8088", "",
 *                                  "Contributed by Someone", 0 };
 *
 * Call the plain one from os88_about(), which arrives with NO clip region
 * armed, and the _d one from os88_paint(), where re-arming would throw that
 * paint's damage rect away. You keep the flag and the dismissal; the widget
 * only draws. Needs CC_HAS_ABOUT and %define OS88UI_ABOUT. */
void os88_about_card(void *win, const char **lines);
void os88_about_card_d(void *win, const char **lines);

/* os88_wm_timer - arm your class's ontimer: ticks from now at 18.2 Hz, 0
 * cancels. 0 = armed, -1 = REFUSED (kern_small has no timer) - TEST IT and
 * have a second path (SPEC.md 13.8.2). Needs CC_HAS_ONTIMER. */
int  os88_wm_timer(void *win, int ticks);

/* os88_wm_wake - post the kick (SPEC.md 74.1): os88_onwake() runs on the UI
 * task, lock free, a few event-loop passes later. Any context - a callback,
 * the handler itself, a worker; no lock needed. Returns 0 when a wake is
 * queued for this window (posted now, or one was ALREADY waiting - the kernel
 * keeps at most one per window, so kicking from every callback is free and
 * cannot fill the 16-record event ring), -1 when the ring was full of other
 * events and nothing was posted: kick again from your next callback.
 * Needs CC_HAS_ONWAKE, like the installer: a wake with no handler dispatches
 * to nothing, so a package without one does not carry the thunk. */
int os88_wm_wake(void *win);

/* os88_fullscreen - SPEC.md 11.2's latch: your window's frame becomes the
 * whole screen, menu bar and dock included, until you let go. Call it with
 * the gfx lock held (a callback holds it). enter != 0 takes the screen and
 * returns -1 if another window already has it; 0 gives it back. The kernel
 * repaints you whole either way. Exiting is YOUR job - the bar is unreachable
 * meanwhile - and 11.2.1's F/Esc is the convention; a terminal that owns both
 * keys states its own chord (74.2). NOT the exclusive bracket of SPEC.md 53. */
int os88_fullscreen(void *win, int enter);

/* --- the exclusive bracket (SPEC.md 53) ------------------------------------
 * os88_fullscreen() above is a WINDOW the size of the screen. This is the
 * other thing: your app BORROWS THE MACHINE. Multitasking is suspended, every
 * kernel drawer is parked, and the video mode is yours to set.
 *
 * NEEDS `%define CC_HAS_FSX` IN YOUR .asm SHIM - one line covers all four,
 * and without it these prototypes have no bodies and nasm answers `binary
 * output format does not support external references` from a line in
 * build/*.gen.asm you did not write.
 *
 * NOTHING IN THE TOOLCHAIN ENFORCES ANY OF THE RULES, which is why the whole
 * bracket belongs in ONE function whose header comment is the rule list
 * (docs/APPLE2-SPEC.md section 13.3 is the worked example):
 *
 *   - the entry passed to os88_fsx_run() is a plain RESIDENT function whose
 *     address is taken, and must NEVER be an ovl_ - tools/cc8086.py refuses
 *     that address by name, because the bracket has parked the machine that
 *     would have to load the module;
 *   - after your first os88_fsx_mode() every drawing slot renders DESKTOP
 *     geometry into a foreign framebuffer and is off-limits until you return;
 *   - keys come from a polled int 16h and the mouse from os88_mouse(), with
 *     YOU edge-detecting the buttons: no events are dispatched in here;
 *   - pace with os88_fsx_wait() and never os88_task_sleep(), which returns at
 *     once because nothing else is eligible;
 *   - never touch PIT channel 0, the sound ports or an int 10h mode set;
 *   - the exit is your entry RETURNING, on SPEC.md 11.2.1's F with Esc as the
 *     escape hatch - or on Ctrl+F where your app TAKES TYPED TEXT, which is
 *     11.2.1's own exemption and is the case of every emulator and every
 *     terminal: a bare letter is not yours to bind when every letter belongs
 *     to the guest, and Esc usually belongs to it too
 *     (docs/APPLE2-SPEC.md section 13.3 is the worked example, and it states
 *     its departure rather than assuming it). The ~200 ms wm_paint_all the
 *     exit costs is paid once.
 *
 * The file slots, os88_mouse(), os88_ticks(), the sound, memory and cpu slots
 * and these four stay legal throughout. */
int os88_fsx_caps(void *win, int *kind);         /* -> FSXM_* mask; *kind =
                                                  * OS88_VID_* of the display
                                                  * that window is on. Any
                                                  * context - grey a mode row
                                                  * with it before entering
                                                  * (47). `kind` is an
                                                  * out-parameter and must be
                                                  * a static (rule 1) */
int os88_fsx_pick(void *win, int want, int *kd); /* the FULL-SCREEN TARGET
                                                  * (SPEC.md 53.1.2.1): the
                                                  * window's own display when
                                                  * it can set one of `want`
                                                  * (1 << FSXM_* bits), else
                                                  * the first that can. ->
                                                  * those modes, 0 = none on
                                                  * the machine. *kd: low byte
                                                  * the target's OS88_VID_*,
                                                  * high byte the display -
                                                  * os88_fsx_run(e, win,
                                                  * flags | (kd & 0xFF00)).
                                                  * A static (rule 1). For a
                                                  * MODE-SETTING bracket only;
                                                  * the window's own DRAWING
                                                  * asks os88_wm_display() */
int os88_fsx_run(void (*entry)(void), void *win, int flags);
int os88_fsx_mode(int id, void *fsi);            /* fsi = a static block of
                                                  * OS88_FSI_SIZE bytes */
int os88_fsx_wait(int kind);                     /* ...and it is the PRESENT
                                                  * as well as the clock */

#define OS88_FSXM_TEXT80 0                       /* SPEC.md 53.4's ids - bit n
                                                  * of the caps mask is id n */
#define OS88_FSXM_TEXT40 1
#define OS88_FSXM_CGA320 2
#define OS88_FSXM_CGA640 3                       /* 640x200x2   CGA/VGA */
#define OS88_FSXM_HERC   4                       /* 720x348     HERC */
#define OS88_FSXM_VGA0D  5                       /* 320x200x16  VGA, EGA (no
                                                  * DAC there, 2 pages) */
#define OS88_FSXM_VGA13  6                       /* 320x200x256 VGA */
#define OS88_FSXM_VGA12  7
#define OS88_FSXM_MODEX  8
#define OS88_FSXC_PAGE1  0x8000                  /* NOT an id: a Hercules whose
                                                  * page 1 will flip (53.10.2).
                                                  * An int mask with it is
                                                  * NEGATIVE - mask it off,
                                                  * never test `caps > 0` */

#define OS88_FSXF_KEEPWORKER 1                   /* os88_fsx_run() flags */
#define OS88_FSXF_FASTTICK   2

#define OS88_FSXW_TICK  0                        /* os88_fsx_wait() clocks */
#define OS88_FSXW_VSYNC 1
#define OS88_FSXW_FRAME 2

/* The block os88_fsx_mode() fills - SPEC.md 53.4's FSI_*, as BYTE offsets
 * into a static char array, because a C struct here would have to promise an
 * alignment nasm does not. */
#define OS88_FSI_SEG    0                        /* word: framebuffer segment */
#define OS88_FSI_W      2                        /* word: width in pixels */
#define OS88_FSI_H      4                        /* word: height in pixels */
#define OS88_FSI_STRIDE 6                        /* word: bytes per row */
#define OS88_FSI_FLAGS  8                        /* byte: bit0 text, bit1
                                                  * planar, bit2 banked */
#define OS88_FSI_BPP    9                        /* byte */
#define OS88_FSI_BANKS  10                       /* byte: 1 = linear */
#define OS88_FSI_PAGES  11                       /* byte */
#define OS88_FSI_BSTEP  12                       /* word: bank step in bytes */
#define OS88_FSI_MODE   14                       /* byte: the id, echoed */
#define OS88_FSI_SIZE   16

/* The three the bracket's FOUR do not cover, wrapped for LEMMINGS (SPEC.md
 * 114) and gated like every thunk by the C's own use set (SPEC.md 73.9.1),
 * so a package that names none of them carries none of them. */
int os88_fsx_page(int page);                     /* show FSI_PAGES' page n,
                                                  * latched at retrace and
                                                  * waited for (53.10): 0 =
                                                  * on the glass, -1 = no
                                                  * bracket, no mode, or one
                                                  * page. Mode X 3, mode 0Dh
                                                  * 8 (2 on an EGA), HERC 2;
                                                  * page n is at n * stride *
                                                  * height in each plane */
int os88_fsx_surf(struct os88_rect *r);          /* the rect the bracket
                                                  * OWNS (53.7.1), inclusive
                                                  * like every rect here - on
                                                  * a two-display SAME-MODE
                                                  * bracket it is not at 0,0.
                                                  * 0 = filled, -1 = none */

/* Read the keyboard inside the bracket - no event is dispatched there and the
 * contract is that the app polls (53.1). wait == 0 peeks and answers 0 when
 * nothing is there. The answer is (scan << 8) | ascii. It uses the enhanced
 * BIOS pair where the BIOS says it has one (0040:0096 bit 4) and the original
 * pair where it does not - so F11 and F12 arrive on an AT and are ABSENT on an
 * 83-key XT, which is a fact to grey with (SPEC.md 47) rather than a defect. */
int os88_fsx_key(int wait);

/* --- tasks and time (SPEC.md 8, 20.6) ------------------------------------- */
void os88_task_yield(void);
void os88_task_sleep(int ticks);                 /* 18 ticks ~ 1 second */
unsigned os88_ticks(void);
unsigned os88_boot_ticks(void);                  /* 0xFFFF = never stamped */

/* os88_task_spawn - start os88_worker(). Call it from a callback (the gfx
 * lock HELD - that is required, not allowed), never from os88_main(). Returns
 * 0, or -1 refused: you already have a worker, or the 12-slot task table is
 * full. A refusal is NORMAL and transient - degrade and retry later, do not
 * abort. Needs CC_HAS_WORKER. */
int os88_task_spawn(void *win);

/* os88_task_alive - from YOUR WORKER only, with the gfx lock NOT held (it is
 * not reentrant: calling this while holding it deadlocks the machine). It
 * NEVER RETURNS if your close box was clicked - the kernel tears the instance
 * down inside this call. */
void os88_task_alive(void *win);

/* --- input, video, the machine ------------------------------------------- */
void os88_mouse(struct os88_mouse *m);
/* os88_key_down - is that make scancode down RIGHT NOW (SPEC.md 9.7)? 1 down,
 * 0 up. os88_onkey delivers PRESSES only, so this is the only way to model a
 * key as a LEVEL - a held cursor key, a joystick keyset, Ctrl+digit.
 * ASKING IS WHAT ARMS IT: the first call clears and arms the kernel's map and
 * always answers 0. Ask it ONCE from os88_main() and ignore that answer;
 * arming it from a callback erases the make os88_onkey has already seen.
 * It is ADVICE, NOT AN ORACLE: a break code the ISR missed leaves that key
 * reading down until it is pressed again. Bound what a "yes" makes you do. */
int  os88_key_down(int scan);

/* os88_key_map - every key at once (SPEC.md 9.7.3): the kernel's whole
 * key-state map copied into map[OS88_KEYMAP_BYTES], bit (s & 7) of byte
 * (s >> 3) set while make scancode s is held - OS88_KEYMAP_HELD(map, s) asks
 * one key of the copy. ONE kernel crossing for every key a frame reads, where
 * os88_key_down is one EACH: a loop asking three keys or more is ahead. map
 * must be static (SPEC.md 73: never the address of an automatic). It ARMS the
 * map as os88_key_down does, so the first answer is all up, and it is the
 * same advice, not an oracle. Answers 0 = copied, -1 = REFUSED (kern_small,
 * which leaves map as it was - a static starts all up) - TEST IT: a program
 * that runs there polls os88_key_down instead. */
#define OS88_KEYMAP_BYTES 16
#define OS88_KEYMAP_HELD(map, s) ((map)[(s) >> 3] & (1 << ((s) & 7)))
int  os88_key_map(unsigned char *map);

/* ALT+ENTER, THE FULL-SCREEN KEY (SPEC.md 11.2.1.1). os88_onkey is handed
 * ascii 0 with OS88_SCAN_ENTER for it - the code an enhanced ROM gives, and
 * the code the kernel SYNTHESISES on every ROM that does not, which is most
 * of them: no XT BIOS enqueues this combination at all (SPEC.md 9.7.1).
 * Two things it needs from you:
 *   - ask os88_key_down(OS88_SCAN_ALT) ONCE from os88_main(), because the
 *     kernel's latch rides on the key-state map and the map does not exist
 *     until something asks. Without it the chord is silently dead.
 *   - test it ABOVE any ascii handling, since ascii is 0.
 * A window on SPEC.md 11.2's latch keeps taking os88_onkey while it is full
 * screen, so one test is both directions. */
#define OS88_SCAN_ENTER 0x1C
#define OS88_SCAN_ALT   0x38

int  os88_evq_pending(void);                     /* events queued BEHIND the
                                                  * one being dispatched (13.4)
                                                  * - "am I about to be asked
                                                  * to do this again?" */
void os88_video(struct os88_video *v);           /* ASK THIS, do not assume
                                                  * 640x480: two adapters of
                                                  * three are something else */
int  os88_cpu(void);                             /* OS88_CPU_* - a fact to
                                                  * test, not a guess (73.11) */
void os88_srand(int seed);
int  os88_rand(void);

/* --- sound, the resident half only (SPEC.md 34) --------------------------- */
int os88_snd_caps(void);                         /* SND_CAP_* bits */
int os88_snd_tone(int hz, int ticks, int prio);  /* hz 0 = off, ticks 0 = until
                                                  * off, prio 0x40 is the
                                                  * default. -1 = refused.
                                                  * Worker-safe; ask for a
                                                  * DURATION and it silences
                                                  * itself */

/* --- files (SPEC.md 18.4, 19) --------------------------------------------
 * UI-TASK CONTEXT ONLY: os88_main(), a window callback, a menu command or
 * os88_onfile(). NEVER from your worker - the kernel cannot enforce it and a
 * second concurrent caller corrupts the FAT. A write stalls every painter for
 * its duration, so never from os88_paint().
 *
 * Names resolve in YOUR INSTANCE's current directory (19.2.1) - the folder
 * you were launched from until a dialog moves you - so a Save that means
 * "where my Save As went" is just a Save.
 *
 * The 32-bit count the slots take is capped at 16 bits here, which costs
 * nothing a package can reach in its own data: your image and bss together
 * cap at 63.5KB, and anything bigger belongs in a claim, which the _seg forms
 * read into - and _huge, below, takes the whole 32 bits for a claim of any
 * size.
 * A _seg base MUST BE 512-BYTE ALIGNED (SPEC.md 2.1.1: every disk-visible
 * base is): a claim's own base is (the kernel's guard 6b - KB-granular
 * blocks from a 512-aligned heap), and so is any offset into it that is a
 * multiple of 0x200 (seg + 0x20, + 0x40, ...; under kern_mega's protected
 * mode EVERY claim is a selector and takes no arithmetic at all - use the
 * _segoff forms below, or os88_seg_sub) - but seg + 0x10 is NOT, and
 * int 13h answers a run that then straddles a 64KB physical page with
 * error 09h on real hardware, which QEMU never shows. Read to an aligned
 * offset and move the bytes yourself if they must sit elsewhere (SPEC.md
 * 71's loader is the worked example). A DS-relative buffer (the non-_seg
 * forms) is copied through the kernel and has no such rule.
 * Every one of these sets os88_ferr(). */
unsigned os88_file_read(const char *name, void *buf, unsigned cap);
unsigned os88_file_read_seg(const char *name, unsigned seg, unsigned cap);
int os88_file_write(const char *name, const void *buf, unsigned count);
int os88_file_write_seg(const char *name, unsigned seg, unsigned count);
/* ...and at an OFFSET into the claim, a multiple of 512 like the base. THE
 * WAY to name part of a claim: `seg + 0x20` is arithmetic on the segment,
 * and on kern_mega EVERY claim is a SELECTOR, which arithmetic breaks -
 * claim + offset does not (KERN-MEGA-PLAN 14.12, KERN-MEGA-MEMORY-PLAN MC7) */
unsigned os88_file_read_segoff(const char *name, unsigned seg, unsigned off,
                               unsigned cap);
int os88_file_write_segoff(const char *name, unsigned seg, unsigned off,
                           unsigned count);
int os88_file_append(const char *name, const void *buf, unsigned count);
/* ...and the WHOLE 32-bit count, into or out of a claim from its base: a file
 * of any size and an os88_mem_huge() claim of any size, which the kernel walks
 * by its own step (SPEC.md 18.4.1). Two words, as os88_file_read_at's offset.
 * The read answers the size's LOW word and os88_file_hi() its high word;
 * os88_ferr() says whether a 0 is a refusal (MEGA-HUGE-PLAN F7) */
unsigned os88_file_read_huge(const char *name, unsigned seg,
                             unsigned cap_lo, unsigned cap_hi);
int os88_file_write_huge(const char *name, unsigned seg,
                         unsigned n_lo, unsigned n_hi);
unsigned os88_file_hi(void);

/* os88_file_read_at - ONE CHUNK of a file, by byte offset (18.4.4), and the
 * read half of the pair whose write half is os88_file_append(). This is how a
 * package looks at a file it could never hold: os88_file_read() refuses a
 * short buffer with FERR_BIG and reads nothing, so "read the header, then
 * decide whether to read the rest" cannot be said with it.
 *
 * The offset is TWO WORDS because it is genuinely 32 bits and there is no
 * such type here (rule 4) - the same shape struct os88_find's size_lo /
 * size_hi and os88_onfile()'s size arguments already use. Reading a header is
 * os88_file_read_at(name, buf, cluster_bytes, 0, 0).
 *
 * The ANSWER is one word and exact: it is bounded by cap, which is an
 * unsigned. 0 means either "at or past the end" - how the loop terminates -
 * or a refusal, and os88_ferr() is what tells them apart.
 *
 * THE OFFSET AND THE CAPACITY MUST EACH BE A WHOLE NUMBER OF CLUSTERS
 * (os88_disk_cluster_sectors() * 512) or you get FERR_NAME - refused, never
 * mis-read. The final chunk is the exception the arithmetic makes for itself:
 * a tail shorter than a cluster is delivered whole and the next call answers
 * 0. It is STATELESS - the offset is the whole argument - which is what lets
 * you write between two reads. */
unsigned os88_file_read_at(const char *name, void *buf, unsigned cap,
                           unsigned off_lo, unsigned off_hi);
/* ...INTO A CLAIM: seg:off rather than your own data, every rule above the
 * same. off is a multiple of 512 and off + cap stays inside seg's 64KB - for a
 * huge claim, one window, base + k * os88_mem_huge_step() */
unsigned os88_file_read_at_seg(const char *name, unsigned seg, unsigned off,
                               unsigned cap, unsigned foff_lo,
                               unsigned foff_hi);
int os88_file_delete(const char *name);
int os88_file_rename(const char *oldname, const char *newname);
int os88_file_mkdir(const char *name);

/* os88_file_copy / os88_file_move - ONE ENTRY from one folder to another, by
 * the kernel's own engine (SPEC.md 22.24) - one cell, two verbs, and these
 * are its two names. A struct os88_place is what os88_file_here() fills and
 * os88_file_goto() takes, so "copy this to where I was standing" needs no
 * vocabulary of its own. It lands under the SAME NAME; a copy that renames is
 * a copy and then os88_file_rename().
 *
 * Reach for the copy rather than writing the loop. It streams through a
 * buffer it claims and gives back, takes the redirector's own fast path when
 * both ends are on one remote volume, and DELETES A PARTIAL DESTINATION when
 * anything fails - and that last one is the half a hand-rolled copy in C gets
 * wrong, because it is the path you cannot easily test.
 *
 * os88_file_move() is the file manager's Cut. On one volume it REWRITES THE
 * DIRECTORY ENTRY and moves no data at all, so a 100KB file costs a directory
 * write instead of 100KB out through a buffer and 100KB back; where that
 * declines - two volumes, a destination that already holds the name, a
 * folder with no free slot - it copies and then deletes the source, so there
 * is no "not attempted" answer to handle any more. A folder moves with
 * everything under it. Either verb REPLACES a file of that name at the
 * destination, as a paste answered "replace all" would.
 *
 * Both return 0, or -1 with os88_ferr() set: FERR_EXIST when the destination
 * is the folder the entry is already in (nothing was written), FERR_FULL
 * when the engine cannot claim its buffer - a same-volume move needs none -
 * and FERR_NODISK while the user's own Cut/Copy/Paste is running. */
int os88_file_copy(const char *name, const struct os88_place *from,
                   const struct os88_place *to);
int os88_file_move(const char *name, const struct os88_place *from,
                   const struct os88_place *to);

/* os88_ferr - the FERR_* of the last file call, 0 if it succeeded. It is one
 * word of the runtime's bss and every file thunk writes it, so read it before
 * the next call. os88_file_read() answers 0 bytes both for an empty file and
 * for a failure; this is what tells them apart. */
int os88_ferr(void);

/* os88_file_find - by ORDINAL, no cursor anywhere (19.7.1): ask for 0, then
 * for what it returns. -1 = the end. Every step between two of these - a
 * read, a write - walks directories itself, which is exactly why there is no
 * find-first/find-next state to be destroyed. */
int os88_file_find(int ordinal, struct os88_find *f);

/* os88_file_find_seq - the same walk by TOKEN (19.7.1.1): ask for 0, then for
 * what it returns; -1 = the end. LINEAR where os88_file_find is N(N+1)/2
 * entry visits over a listing. The token is a POSITION in the current folder
 * and not an ordinal: start again from 0 when the folder changes, and count
 * entries yourself. */
int os88_file_find_seq(int token, struct os88_find *f);

unsigned os88_disk_free_kb(void);                /* the 32-bit answer, shifted
                                                  * into KB in assembly */
int os88_disk_cluster_sectors(void);             /* chunk sizes are multiples
                                                  * of this - at BOTH ends of
                                                  * a copy (18.4.4) */

void os88_file_here(struct os88_place *p);       /* bank where you stand... */
int  os88_file_goto(struct os88_place *p);       /* ...and come back. A
                                                  * REMOUNT for DISPLAY - real
                                                  * floppy I/O. To read or
                                                  * write by name, stand with
                                                  * os88_file_goto_q_mark() */

/* os88_file_goto_q_mark - stand in another folder QUIETLY, and STAY there
 * (SPEC.md 74.1, 19.2.2). Inside the volume you are on it is a word - no disk
 * I/O - and across volumes a quiet mount that skips the listing, the sort and
 * the icon harvest; and unlike OSAPI_FILE_GOTO_Q (deliberately not wrapped)
 * your instance's own folder moves with it, so the very next os88_file_*
 * resolves THERE rather than being re-stood where you were launched. A CP/M
 * drive is a folder, and this is how a drive switch costs one word. 0 moved,
 * -1 refused (os88_ferr() says why). It does not fill any Disk window's
 * listing, so it is not the one to call before showing a folder. */
int  os88_file_goto_q_mark(unsigned clus, int vol);
/* os88_file_place - OSAPI_FILE_PLACE, a folder in 32 bits (SPEC.md 19.12.8).
 * verb = an OS88_FPL_*; name is read by OS88_FPL_STAT only and may be 0 for
 * every other verb. 0, or -1 with os88_ferr() set (1 = no such door: this is
 * not kern_mega, and struct os88_place says everything). */
int  os88_file_place(int verb, struct os88_fplace *p, const char *name);
int  os88_vol_sys(void);                         /* the volume this machine
                                                  * BOOTED from */

/* os88_file_dlg - the Standard File dialog (SPEC.md 38). It does NOT block:
 * it returns with the dialog on screen and calls os88_onfile() much later.
 * Cancel calls nothing at all. Call it from a menu command or a key handler,
 * never from os88_paint(). Returns -1 refused (one is already up).
 * defname may be 0. Needs CC_HAS_FDLG.
 *
 * USE THE SIZE os88_onfile() IS GIVEN TO REFUSE BEFORE YOU TOUCH THE DISK.
 * It is free - the dialog read it out of the mount snapshot - and refusing
 * after a read is not: 116KB off a floppy is about ten seconds of motor, and
 * the user cannot tell that from a load that works. */
int os88_file_dlg(int mode, void *win, const char *defname);

/* os88_arg_file - the document this instance was launched to open (54.5).
 * Copies the name into your 13-byte buffer and fills p with the folder it
 * lives in, which is exactly what os88_file_goto() takes. Returns 0, or -1 if
 * this instance was launched empty (the ordinary case). READ-AND-CLEAR: the
 * first caller gets it. */
int os88_arg_file(char *name13, struct os88_place *p);

/* os88_assoc_set - claim an extension for this program (54.5), from
 * os88_main(). ext is up to 3 characters and stem up to 8, both uppercase;
 * this pads them. Your icon becomes the mark its documents carry. */
int os88_assoc_set(const char *ext, const char *stem);

/* os88_assoc_flush - bring volume vol's ASSOC.DAT up to date with the
 * packages on it (54.7.6): after copying packages onto a disk, so the next
 * boot knows their icons, their extensions and where they are. flags is 0
 * (incremental) or the OS88_ASSOC_* bits: FULL reads every package the old
 * cache did not hold; NOFLUSH|HOLD loads the writer and keeps it (call it
 * BEFORE replacing system files), NOFLUSH alone releases it - on every way
 * out. Returns 0, or -1 if it could not (a full or write-protected disk, no
 * system disk, kern_small). */
#define OS88_ASSOC_FULL    1
#define OS88_ASSOC_HOLD    2
#define OS88_ASSOC_NOFLUSH 4
int os88_assoc_flush(int vol, int flags);

/* The batch bracket (18.9.3): between these two a floppy may reuse its banked
 * BPB instead of re-reading LBA 0 at every volume switch - one call and one
 * revolution per switch, on a copy or an install. It nests, and any
 * os88_gfx_unlock() ends it, so it cannot be left open across a moment the
 * user could reach the drive. */
void os88_batch_begin(void);
void os88_batch_end(void);

/* --- memory beyond your region (SPEC.md 50.3) ----------------------------
 * Your image and bss together cap at 63.5KB (APP_MAX_SIZE), and a C package
 * meets that two to four times sooner than an assembly one. Anything bigger
 * is a claim: os88_mem_claim() answers a SEGMENT, which the _seg file calls
 * take and os88_peek()/os88_poke() reach a byte at a time. The kernel frees
 * your claims when your instance dies, so there is no teardown to write.
 * Size yourself from os88_mem_largest_kb(), never from int 12h. The kernel
 * counts in PARAGRAPHS alone since kernel size pass 19 (SPEC.md 50.3.7):
 * these KB forms shift in their thunk, so a size you know as a CONSTANT is
 * cheaper as os88_mem_claim_p(KB * 64) below, and a package that uses only
 * the _p forms carries no shift at all. */
unsigned os88_mem_claim(int kb);                 /* 0 = refused */
int      os88_mem_free(unsigned seg);
unsigned os88_mem_regrow(unsigned seg, int kb);  /* 0 = refused and the old
                                                  * claim is untouched;
                                                  * otherwise the base NOW,
                                                  * which may have MOVED.
                                                  * kb >= 1024 is an
                                                  * os88_mem_huge claim's,
                                                  * above 1MB on kern_mega
                                                  * (MEMH_REGROW, SPEC.md
                                                  * 50.3.5) */
/* os88_mem_huge - a claim of ANY size (SPEC.md 50.3.5): 0 = refused, else its
 * first segment or selector; os88_mem_huge_step() is what to add to it for
 * each 64KB - 0x1000 on a real-mode kernel, 8 under kern_mega's protected
 * mode, where every claim is a run of selectors. base + k * step is the one
 * segment arithmetic a claim allows, and only a huge claim allows it.
 * Never pass kb = 0: that is OSAPI_MEM_HUGE's ASK (KERN-MEGA-MEMORY-PLAN
 * MC5), which answers in AX and claims nothing, and this wrapper returns DX,
 * so on kern_mega it would hand back a value that is no claim */
unsigned os88_mem_huge(int kb);
unsigned os88_mem_huge_step(void);
/* os88_mem_huge_w - the same claim with a window every 32KB or 16KB, each
 * 64KB long (SPEC.md 50.3.5): win = 0 (every 64KB, os88_mem_huge's),
 * OS88_HUGE_W32 or OS88_HUGE_W16. With os88_mem_huge_step() == 8 the windows
 * are the ones asked for and window k is base + 8k, so ANY 32KB (16KB) of the
 * claim is whole in window (offset / 32KB) at (offset % 32KB); with 0x1000
 * it is one conventional segment, and seg + (offset >> 4) reaches any of it.
 * Such a claim never bridges the pool and the heap, and never regrows.
 * os88_mem_huge_ask - the most KB os88_mem_huge_w(kb, win) is given NOW,
 * nothing claimed (OSAPI_MEM_HUGE's AX = 0 ask, for that shape): claim
 * exactly that and it is had. Every kernel answers it */
#define OS88_HUGE_W32 0x8000
#define OS88_HUGE_W16 0x4000
unsigned os88_mem_huge_w(int kb, unsigned win);
unsigned os88_mem_huge_ask(unsigned win);
/* os88_seg_para - the PARAGRAPH under a segment or selector below 1MB:
 * the segment itself on every real-mode kernel, and under kern_mega, where
 * every claim is a selector (KERN-MEGA-MEMORY-PLAN MC7), its descriptor's
 * base / 16. A distance between two claims or parts, in paragraphs, is a
 * difference of two of these and never of the values themselves */
unsigned os88_seg_para(unsigned seg);
/* os88_seg_sub - "seg + para" for a claim or region of yours, as a value that
 * is right on EVERY kernel (OSAPI_SEG's SEG_SUB, SPEC.md 50.6.11): a DATA
 * selector based `para` paragraphs in, `len` paragraphs long (0 = to the
 * claim's end, 64KB at most). It is STABLE - the same arguments answer the
 * same selector - and it moves and goes with the claim, so make a FIXED set
 * once (one per 32KB of a big claim, one per plane) and keep them. 0 =
 * refused, no LDT entry free. On every real-mode kernel it answers seg + para
 * itself, so a value kept across a compaction there is a segment INSIDE the
 * claim and a relocation proc moves it as it moves any derived segment. */
unsigned os88_seg_sub(unsigned seg, unsigned para, unsigned len);
/* os88_mem_largest_kb / os88_mem_total_kb - the largest claim os88_mem_claim()
 * is given now and the total free KB you can claim from. On kern_mega they
 * count the POOL above 1MB as well, where an OS88_HIGHMEM package's claims of
 * 64KB or less go first (OSAPI_MEM_HUGE's MEMH_AVAIL ask, MEGA-HUGE-PLAN F6):
 * they were the conventional heap's alone, and refused programs the pool
 * would have served. One claim over 64KB: os88_mem_huge_ask() */
unsigned os88_mem_largest_kb(void);
unsigned os88_mem_total_kb(void);
/* ...and the same heap counted in PARAGRAPHS (SPEC.md 50.3.7), the kernel's
 * own unit. Every claim is rounded to the heap's granule - 32 paragraphs,
 * 512 bytes, today - so the KB calls above can never ask for less than a KB, and a size
 * that is really a byte count pays half a granule more on average through
 * them. OS88_BYTES_PARA(n) is the paragraphs to ask for n bytes. A claim
 * from either is freed by os88_mem_free and declared by os88_mem_movable. */
#define OS88_BYTES_PARA(n) (((n) + 15) >> 4)
unsigned os88_mem_claim_p(unsigned paras);       /* 0 = refused */
unsigned os88_mem_regrow_p(unsigned seg, unsigned paras); /* as _regrow */
unsigned os88_mem_largest_p(void);  /* the CONVENTIONAL heap's, exact to the
                                     * granule, on every kernel */

/* --- letting the compactor MOVE a claim (SPEC.md 66) ----------------------
 * A claim is born PINNED, and a pinned claim sitting in the middle of the
 * arena is a wall the heap cannot close over for as long as you hold it
 * (SPEC.md 50.3). Declaring one movable is two lines and it is the whole of
 * what a C package could not do until now:
 *
 *     %define CC_HAS_ONMOVE            (in your .asm shim)
 *
 *     static unsigned my_seg;
 *     void os88_onmove(unsigned was, unsigned now)
 *     {   if (my_seg == was) my_seg = now;   }
 *
 *     my_seg = os88_mem_claim(32);
 *     os88_mem_movable(my_seg, 1);
 *
 * THREE RULES, and each of them has cost this project a defect:
 *
 *   1. FIX EVERY WORD THAT NAMES THE BLOCK, not the first one you think of.
 *      A second copy of the segment kept anywhere - a cached base, a
 *      "current" pointer, a scratch you handed a library - is stale the
 *      instant this returns. SPEC.md 66.1 is the record of a design that
 *      failed on exactly that.
 *   2. THE HANDLER MAY NOT CLAIM, FREE, YIELD, DRAW OR TOUCH A FILE
 *      (SPEC.md 66.3 rule 3). It runs INSIDE the compaction, and any of those
 *      re-enters the walk that is calling it. Assignments and arithmetic only.
 *   3. PIN IT AROUND A FILE CALL. If the block is the ES:BX of an
 *      os88_file_read()/write(), pin it first and declare it again after
 *      (SPEC.md 66.9 reason 4) - a file call claims, so a compaction inside
 *      one moves the buffer out from under a transfer the kernel already has
 *      the address of.
 *
 * The kernel will not move it while a WORKER of yours could be running in it
 * (SPEC.md 66.5), so a package with no worker gets this for free and one with
 * a worker gets it whenever that worker is parked.
 *
 * YOUR REGION moves too (crt0 declares it), and your C needs telling of that
 * only if your ASSEMBLY banked your own DS somewhere - a VM that hands a
 * callback its segment back, say. Then add
 *
 *     %define CC_ONMOVE_REGION         (beside CC_HAS_ONMOVE)
 *
 * and os88_onmove() is called with the region's two bases as well (SPEC.md
 * 73.14.2.1, WEAVE-SPEC 1.2.6's wvm_ourds). */
int os88_mem_movable(unsigned seg, int on);   /* on: 1 = movable, 0 = pin.
                                               * 0 = the kernel took it,
                                               * -1 = refused. ALWAYS take
                                               * the answer */
void os88_onmove(unsigned was, unsigned now); /* YOU define this, under
                                               * %define CC_HAS_ONMOVE */

/* --- and your REGION, if you hired a worker (SPEC.md 66.6.2) ---------------
 * Your region - the block your code, your literals and your statics live in -
 * is a claim like any other, and os88_mem_movable(<your segment>, 1) declares
 * it. But the moment you call os88_task_spawn() the kernel has written your
 * segment into that worker's frame, and its own call chain has pushed it again
 * since, at depths nothing can compute. So a region with a worker stays PINNED
 * however you declare it - unless you say this:
 *
 *     os88_task_restartable(1);      // in os88_main(), for a poller
 *
 * WHAT YOU ARE ASSERTING is stronger than os88_mem_parksafe() and the
 * difference is the whole of it: parksafe says "you may STOP my worker here",
 * this says "you may DISCARD what it is standing on and start it again".
 * os88_worker() begins AGAIN - it does not resume. Everything it needs must
 * live in a static (which moves with your region) or in a claim of its own
 * (which has os88_onmove), and never in an automatic across the declaration.
 *
 * WHEN IT IS TRUE. The kernel only ever restarts a PARKED worker, and a worker
 * parks inside os88_task_alive(). So a loop of the ordinary shape -
 *
 *     for (;;) { os88_task_alive(win); os88_task_sleep(n); ...statics... }
 *
 * - is restartable at the one point it can be restarted at, and may declare
 * once and leave it. What changes that is os88_mem_parksafe(): with BOTH
 * declared your worker can also be stopped, and therefore restarted, while it
 * is blocked in os88_gfx_lock() - which is anywhere in your loop, including
 * halfway through a frame. If that costs you something, declare this as a
 * WINDOW instead: turn it on immediately before os88_task_alive() and off
 * immediately after.
 *
 * THE ASYMMETRY TO WEIGH: parksafe declared wrongly costs you a missed
 * optimisation. This costs you a lost loop iteration - and if your worker was
 * holding something the declaration was wrong about, it costs you
 * correctness. Undeclared is the safe answer and it is the default. */
int os88_task_restartable(int on);            /* on: 1 = you may restart my
                                               * worker at its entry, 0 =
                                               * withdraw. 0 = the kernel took
                                               * it, -1 = refused */

/* --- the PARTS standard (SPEC.md 20.12) ------------------------------------
 * A package that carries more than its own segment - a second segment of
 * code, or an asset it would otherwise trail as a SIDECAR FILE - declares its
 * parts in the shim and the loading is its own:
 *
 *     %define CC_HAS_PARTS
 *     %include "cc/crt0.asm"
 *     CC_PARTS_BEGIN 1
 *       OS88_PART OP_ASSET            ; ...one per part, in file order
 *     CC_PARTS_END
 *
 * ...and the Makefile packs it with `--part build/THING.BIN`. The kernel
 * learns one bit about any of it: that the FILE is longer than the image on
 * purpose. Everything else - sizing, refusing, claiming, reading - happens in
 * the package, after the kernel has already read the image, so a machine that
 * cannot fit it is told so before a disk revolution is spent.
 *
 * crt0 calls op_load before your os88_main(), so by the time C runs the parts
 * are here or the launch has been refused with a toast naming why. What is
 * left is asking where they went.
 *
 * There is deliberately no os88_part_lin(): an OP_XMS part's base is a 32-bit
 * linear address and this dialect has no `long` (docs/C-TOOLCHAIN.md). */
unsigned os88_part_seg(int i);       /* base segment; 0 = it is not here */
/* THE CARVE CAN MOVE, if you say so (SPEC.md 73.14.2.1). The eager parts live
 * in ONE claim, and os88_part_seg's answer is its base plus the part's
 * paragraphs (on kern_mega a selector based there, which the kernel moves
 * with the claim and frees with it, MC7) - so a copy of it you keep on a
 * real-mode kernel (a ROM's segment in a machine record, a table's) is
 * stale the moment the compactor moves that claim, and by default it never
 * does: the carve is pinned. To let it move, say in your shim
 *
 *     %define CC_HAS_ONMOVE
 *     %define CC_ONMOVE_PARTS
 *
 * and make os88_onmove() RE-READ every part segment you keep, on EVERY call:
 *
 *     void os88_onmove(unsigned was, unsigned now)
 *     {   rom_seg = os88_part_seg(0);  ...your other claims, by was/now... }
 *
 * crt0 declares the carve after os88_main() returns, and when it moves calls
 * os88_onmove with the CARVE's two bases, op_seg already answering for the new
 * one - so `was`/`now` match none of your own claims and the re-read is what
 * does the work. os88_part_seg touches no heap and is legal inside the
 * handler. An eager overlay in the carve is re-stamped by crt0 first. */
int os88_part_fetch(int i);          /* an OP_LAZY part, now. 0 ok, -1 refused */
void os88_part_drop(int i);          /* ...and give it back */
/* A FETCHED lazy part can move too, with CC_ONMOVE_PARTS: declare it after
 * os88_part_fetch, and os88_onmove (with the part's own two bases) must
 * re-read os88_part_seg(i) for every copy of its segment you keep - as for
 * the carve. 0 declared, -1 not (not fetched; refused). */
int os88_part_movable(int i);
int os88_part_lazyok(int i);         /* would it fit right now? (SPEC.md 47) */
int os88_part_optok(void);           /* were the OP_OPT scratch parts granted? */

/* Reach into a claim. Two far-segment accessors, because C cannot say `es:`.
 * A byte at a time is ~11 us of near call each: fine for a header, wrong for
 * a copy. Move bulk with os88_seg_get()/os88_seg_put() below, with
 * os88_file_read_seg(), or by blitting out of it with os88_gfx_blit4(),
 * which takes a segment of its own. */
int  os88_peek(unsigned seg, unsigned off);
void os88_poke(unsigned seg, unsigned off, int value);
/* ...and in BULK, n bytes a word at a time, between a claim and your own data
 * (MEGA-HUGE-PLAN F7). off + n stays inside seg's 64KB: a huge claim's next
 * window is base + os88_mem_huge_step() */
void os88_seg_get(void *dst, unsigned seg, unsigned off, unsigned n);
void os88_seg_put(unsigned seg, unsigned off, const void *src, unsigned n);

/* --- the system clipboard (SPEC.md 55) -----------------------------------
 * One text buffer for the whole machine, outliving the app that filled it.
 * All three are legal from a worker as well as a callback. */
int os88_clip_put(const void *text, unsigned len);   /* len 0 EMPTIES it */
int os88_clip_get(void *buf, unsigned cap);          /* bytes copied; ask
                                                      * os88_clip_size() first
                                                      * and grow your buffer */
/* ...and the _seg forms, which os88_file_read_seg is the model for: the text
 * lives in a HEAP CLAIM rather than in your own segment, so a 1KB or 2KB
 * clipboard staging area costs you a claim while the command runs instead of
 * bss for the life of the app. Claim, fill (os88_poke or a mover of your
 * own), put, free. A _seg base needs no alignment - this is memory, not a
 * disk transfer. */
int os88_clip_put_seg(unsigned seg, unsigned off, unsigned len);
int os88_clip_get_seg(unsigned seg, unsigned off, unsigned cap);

int os88_clip_size(void);                            /* -1 = empty */

/* --- a message that costs your window no pixels (SPEC.md 59) -------------
 * An inverse-video strip at the right end of the menu bar, taken down on its
 * own. ticks 0 = about 3 seconds; an EMPTY string retires whatever is up. The
 * text is COPIED, so it may be scratch. Any context, worker included. */
int os88_toast(const char *text, int ticks);

/* --- one operation, one progress bar (SPEC.md 12.8.10) -----------------
 * Tell the file widget that the reads and writes that follow are ONE thing
 * the user is waiting for: bytes_hi:bytes_lo = every byte it will move (a
 * read and then a write of a file is twice its size). The menu bar keeps one
 * bar for it, parked between your callbacks; 0, 0 ends it. 0 = taken, -1 =
 * refused (another program holds it, you already have one open, it could not
 * show, or kern_small) - advisory, your I/O works either way. End only an
 * operation your own begin returned 0 for. UI task. */
int os88_fs_op(unsigned bytes_hi, unsigned bytes_lo);
/* OR'd into bytes_hi at the begin: the owner may FEED the bar between its
 * transfers (OSAPI_FS_PROG) and OSAPI_DECOMP reports its packed bytes into
 * it (SPEC.md 12.8.12; not kern_small). The C SDK wraps neither cell yet. */
#define OS88_FS_FEED 0x8000

/* --- PageDesk's file I/O (docs/PAGEDESK-SPEC.md 6.1, 14) ----------------
 * os88_file_read_seq - OSAPI_FILE_READ_SEQ (SPEC.md 18.4.8): a streaming read
 * into a CLAIM (seg:off) from a 16-byte cursor of your own. Zero the cursor
 * (unsigned cursor[8]) and set the dword at cursor[6], cursor[7] to start or
 * seek (a cluster multiple); cap is a cluster multiple. The answer is the
 * bytes delivered, 0 at the end - os88_ferr() separates that from a refusal.
 * RAW: a compressed file arrives as it sits on the disk.
 * os88_file_write_seq - OSAPI_FILE_WRITE_SEQ (SPEC.md 18.4.9): append count
 * bytes from seg:off; *token is 0 on the first call and carries the stream
 * between calls; flags are WSEQF_* (1 = HELD). 0 = written, -1 = os88_ferr().
 * os88_vol_kind - OSAPI_VOL_KIND: -1 = no such volume, else AL | AH << 8
 * (VK_* / VT_*, os88api.inc). os88_ferr_text copies the kernel's wording for
 * a FERR_* into dst (NUL-terminated, cap counts the NUL). */
unsigned os88_file_read_seq(const char *name, unsigned seg, unsigned off,
                            unsigned cap, unsigned *cursor);
int os88_file_write_seq(const char *name, unsigned seg, unsigned off,
                        unsigned count, unsigned flags, unsigned *token);
int os88_vol_kind(int vol);
void os88_ferr_text(int ferr, char *dst, unsigned cap);

/* --- the joystick (SPEC.md 137.4) ----------------------------------------
 * JOYSTICK.DRV's door through OSAPI_DRV_CALL, BH = DRVC_JOY (11): the C half
 * of apps/os88joy.inc. A joystick ADDS a control and never replaces one
 * (SPEC.md 137.8): ask os88_joy_find() once at start, and keep the keys.
 *
 * os88_joy_find() answers -1 when no joystick driver is attached - kern_small,
 * kern_emu (SPEC.md 137.1), an unticked row - and otherwise (type << 8) |
 * axes: OS88_JOYT_* in the high byte, the OS88_JOYA_* bits answering in the
 * low. No sample is taken.
 *
 * os88_joy_read() takes ONE sample (at most ~2.3 ms with interrupts off,
 * SPEC.md 137.3) and fills the record for stick 0 (A) or 1 (B); -1 = that
 * stick is not answering, and the record is left alone. x and y are signed,
 * -127..127, + = right / down, after calibration, dead zone, Invert and
 * Swap; press holds the presses since that stick's last read, and the read
 * clears them. os88_joy_state() fills the whole-port record, JOYS_* in
 * apps/os88api.inc byte for byte; 0, or -1 with no driver.
 *
 * BOTH RECORDS ARE OUT-PARAMETERS, so each is a `static` and never `&local`
 * (rule 1 above): the driver writes through YOUR segment at the offset you
 * pass, and a stack offset is somewhere else entirely. `char` is signed
 * here, which is what x and y need. */
struct os88_joyrd {                              /* os88_joy_read's */
    char x, y;                                   /* -127..127 */
    unsigned char btn;                           /* held, bit 0 = its first */
    unsigned char press;                         /* since its last read */
    unsigned char dir;                           /* OS88_JOYD_* */
    unsigned char pad;
};
struct os88_joystate {                           /* JOYS_*, JOYS_SIZE = 20 */
    char x1, y1, x2, y2;                         /* stick A, stick B (or the
                                                  * rudder and throttle) */
    unsigned raw[4];                             /* port order, PIT counts;
                                                  * 0xFFFF = not answering */
    unsigned char btn, press, dira, dirb, hat, thr, rud, axes;
};
int os88_joy_find(void);
int os88_joy_read(int stick, struct os88_joyrd *rec);
int os88_joy_state(struct os88_joystate *rec);
#define OS88_JOYA_X1   1                         /* axis bits */
#define OS88_JOYA_Y1   2
#define OS88_JOYA_X2   4
#define OS88_JOYA_Y2   8
#define OS88_JOYD_LEFT  1                        /* directions */
#define OS88_JOYD_RIGHT 2
#define OS88_JOYD_UP    4
#define OS88_JOYD_DOWN  8
#define OS88_JOYT_2B     0                       /* controller types */
#define OS88_JOYT_2X2B   1
#define OS88_JOYT_4B     2
#define OS88_JOYT_FLIGHT 3
#define OS88_JOYT_CHFS   4
#define OS88_JOYT_TMFCS  5
#define OS88_JOY_NONE  0xFFFF

/* --- the runtime's own helpers -------------------------------------------
 * There is no C library here (SPEC.md 73.9: no printf family - it is
 * thousands of bytes for the one conversion a program wanted). These six are
 * hand-written in apps/cc/os88thunk.asm, work on DS only - memset and memcpy
 * are `rep stosb`/`rep movsb` with ES loaded from DS inside the call, which is
 * why compiled C may not spell them itself (SPEC.md 73.5.1) - and are all a
 * package has needed so far.
 *
 * os88_memcpy copies FORWARD, a byte at a time, so it is safe for an
 * OVERLAPPING move to a LOWER address (dst < src: closing a gap, the way a
 * text editor deletes) and wrong for one to a higher address, which needs a
 * backward copy of your own. A non-overlapping copy is either. n = 0 copies
 * nothing. */
void os88_memset(void *p, int c, unsigned n);
void os88_memcpy(void *dst, const void *src, unsigned n);
unsigned os88_strlen(const char *s);
void os88_strcpy(char *dst, const char *src, unsigned cap);  /* always
                                                  * NUL-terminates; cap counts
                                                  * the NUL */
char *os88_utoa(unsigned v, char *dst6);         /* returns dst */
char *os88_itoa(int v, char *dst7);              /* returns dst. Note the
                                                  * compiler's own edge: the
                                                  * literal -32768 does not
                                                  * parse ("Constant too big
                                                  * for 16-bit signed type"),
                                                  * because it is read as a
                                                  * negation of 32768. Write
                                                  * -32767 - 1. The RUNTIME
                                                  * value is fine and prints
                                                  * correctly */

#endif /* OS88_H */
