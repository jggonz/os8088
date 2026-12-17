/* wpmboxb.c - WIN16 fixture (SPEC.md 124.34.6): the program WPMBOX.EXE
 * starts. It sets a WH_MSGFILTER hook (which passes everything on, as
 * WordPerfect's does), shows its own window, and puts up a system-modal
 * MessageBox with an icon, a long text that wraps and the caption "Error".
 * It does not return from MessageBox until the OK button or Enter closes it.
 */
#include <windows.h>
#include <string.h>

static HHOOK hook;
static FARPROC prevhook;

LRESULT __export CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    if (msg == WM_TIMER) {              /* its own window over its own box */
        BringWindowToTop(hwnd);
        return 0;
    }
    if (msg == WM_DESTROY) {
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProc(hwnd, msg, wp, lp);
}

DWORD __export CALLBACK MsgHook(int code, WPARAM wp, LPARAM lp)
{
    return DefHookProc(code, wp, lp, (FARPROC FAR *)&prevhook);
}

int PASCAL WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show)
{
    WNDCLASS wc;
    MSG m;
    HWND me, a;

    memset(&wc, 0, sizeof wc);
    wc.lpfnWndProc = WndProc;
    wc.hInstance = inst;
    wc.hbrBackground = GetStockObject(WHITE_BRUSH);
    wc.lpszClassName = "WPMBOXB";
    RegisterClass(&wc);
    prevhook = SetWindowsHook(WH_MSGFILTER,
                              (HOOKPROC)MakeProcInstance((FARPROC)MsgHook, inst));
    me = CreateWindow("WPMBOXB", "WPMBOXB", WS_OVERLAPPEDWINDOW,
                      60, 60, 240, 120, 0, 0, inst, NULL);
    ShowWindow(me, SW_SHOW);
    SetTimer(me, 1, 300, NULL);
    MessageBox(NULL,
               "The most probable cause of this problem is that there is not "
               "enough memory to perform the requested operation. Close other "
               "applications and try the operation again.",
               "Error", MB_SYSTEMMODAL | MB_ICONHAND);
    a = FindWindow("WPMBOXA", NULL);
    if (a)
        PostMessage(a, WM_CLOSE, 0, 0);
    KillTimer(me, 1);
    DestroyWindow(me);
    while (GetMessage(&m, 0, 0, 0)) {
        TranslateMessage(&m);
        DispatchMessage(&m);
    }
    return m.wParam;
}
