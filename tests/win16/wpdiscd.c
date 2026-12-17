/* wpdiscd.c - WIN16 fixture (SPEC.md 124.34.4.22): a library with nothing
 * but a block of strings (wpdiscd.rc). WPDISC.EXE asks for one with the
 * library's hInstance, which makes the library's resource table the current
 * one while the block is read - when the heap is full, while the discard
 * sweep runs.
 */
#include <windows.h>

int FAR PASCAL LibMain(HINSTANCE inst, WORD dseg, WORD heap, LPSTR cmd)
{
    return 1;
}

int FAR PASCAL WEP(int type)
{
    return 1;
}
