/* wpdisc.c - WIN16 fixture (SPEC.md 124.34.4.22, docs/plans/WIN16-WPWIN-PLAN.md
 * U10): the discard sweep reads a program's resource block in the PROGRAM's
 * resource table, whichever table is current when memory runs short.
 *
 * WordPerfect's Tools pick WinExecs its Speller; while that task loaded, the
 * heap was full and WIN16 looked WordPerfect's cached resource blocks up in
 * the half-made table of the task being loaded - a #GP on kern_mega. The
 * same wrong table is current during a library's resource call, which is
 * what this program makes happen, on purpose:
 *
 *   1. LoadLibrary WPDISCD.DLL (a block of sixteen long strings), and
 *      LoadMenu/DestroyMenu once, so WIN16's menu heap exists.
 *   2. Fill the global heap with fixed blocks, 8 KB, then 1 KB, then 64
 *      bytes, until GlobalAlloc says no, and free one 8 KB block in the
 *      middle: the only hole that is any size.
 *   3. LoadMenu again: its 4.7 KB resource block is read into the hole and,
 *      once the menu is made, stays loaded and unused (WIN16 caches it).
 *   4. LoadString with the LIBRARY's hInstance: its 4 KB block does not fit
 *      beside the menu's, so WIN16 must discard the menu's block - the
 *      program's - while the library's table is the current one. Windows
 *      discards it, and the string reads. The old WIN16 read the menu's
 *      entry in the library's table: it kept the block and the string was
 *      not read, or it freed a block nobody had named.
 *   5. Everything freed, the menu loads again and the string reads again.
 *
 * Its MessageBox is "WPDISC OK" or names each check that failed; the row
 * win16wpdisc reads it off the program's stack (real mode), and
 * win16megawpdisc reads WPDISC.TXT, the same line (kern_mega, restxt.h).
 */
#include <windows.h>
#include <string.h>
#include "restxt.h"

#define NFILL 1100

static HGLOBAL fill[NFILL];
static int nfill;
static char res[200];
static char buf[256];
static int fails;

static void check(int ok, const char *tag)
{
    if (!ok) {
        fails++;
        strcat(res, " ");
        strcat(res, tag);
    }
}

static void fillup(DWORD size)
{
    while (nfill < NFILL && (fill[nfill] = GlobalAlloc(GMEM_FIXED, size)) != 0)
        nfill++;
}

/* the library's string 5 as wpdiscd.rc has it */
static int dllstr(HINSTANCE lib)
{
    int n = LoadString(lib, 5, buf, sizeof buf);

    return n > 200 && strncmp(buf, "String 05 of the library's block: xxx", 37) == 0
        && strcmp(buf + n - 14, " the end of it") == 0;
}

static int menuok(HINSTANCE inst)
{
    HMENU m = LoadMenu(inst, "WPDISC");
    int ok = m != 0 && GetMenuItemCount(m) == 72
             && GetMenuItemID(m, 71) == 171;

    if (m)
        DestroyMenu(m);
    return ok;
}

int PASCAL WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show)
{
    HINSTANCE lib;
    int n8, i;

    strcpy(res, "WPDISC");
    lib = LoadLibrary("WPDISCD.DLL");
    check((UINT)lib >= 32, "lib");
    check(menuok(inst), "menu1");
    if ((UINT)lib >= 32)                /* (WIN16's library part fetched now,
                                         * not with the heap full) */
        check(FindResource(lib, MAKEINTRESOURCE(1), RT_STRING) != 0, "find");

    fillup(8192);
    n8 = nfill;
    fillup(1024);
    fillup(64);
    check(n8 >= 4 && nfill < NFILL, "fill");
    if (n8 >= 4) {
        GlobalFree(fill[n8 / 2]);       /* the one hole */
        fill[n8 / 2] = 0;
        check(menuok(inst), "menu2");   /* its block now in the hole */
        if ((UINT)lib >= 32)
            check(dllstr(lib), "dllstr");
    }

    for (i = 0; i < nfill; i++)
        if (fill[i])
            GlobalFree(fill[i]);
    check(menuok(inst), "menu3");
    if ((UINT)lib >= 32) {
        check(dllstr(lib), "dllstr2");
        FreeLibrary(lib);
    }
    restxt(inst, "WPDISC.TXT", fails ? res : "WPDISC OK");
    MessageBox(NULL, fails ? res : "WPDISC OK", "WPDISC", MB_OK);
    return 0;
}
