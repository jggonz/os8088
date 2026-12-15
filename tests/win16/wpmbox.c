/* wpmbox.c - WIN16 fixture (SPEC.md 124.34.6, docs/plans/WIN16-WPWIN-PLAN.md):
 * the screen WordPerfect 5.2's frame and its error box make. This program is
 * the "frame": it shows its window, WinExecs WPMBOXB.EXE, and from then on
 * brings its window to the front on a timer (as WordPerfect's frame and
 * splash did, over its own error box). WPMBOXB is the second task: it sets a
 * WH_MSGFILTER hook, as WordPerfect's WPCDLL does, shows its own window and
 * puts up MessageBox(MB_SYSTEMMODAL | MB_ICONHAND) with a long text and the
 * caption "Error". On Windows 3.1 a system-modal box stays in front of every
 * window: its title, text and OK button must be on the screen, whole, after
 * this program has fronted its window again and again. The row
 * win16wpmbox reads the screen.
 */
#include <windows.h>
#include <string.h>

LRESULT __export CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    switch (msg) {
    case WM_LBUTTONDOWN:                /* the row clicks on it: Windows drops it */
        SetWindowText(hwnd, "WPMBOX CLICK");
        return 0;
    case WM_TIMER:
        ShowWindow(hwnd, SW_SHOW);
        BringWindowToTop(hwnd);
        return 0;
    case WM_DESTROY:
        KillTimer(hwnd, 1);
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProc(hwnd, msg, wp, lp);
}

int PASCAL WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show)
{
    WNDCLASS wc;
    MSG m;
    HWND me;

    memset(&wc, 0, sizeof wc);
    wc.lpfnWndProc = WndProc;
    wc.hInstance = inst;
    wc.hbrBackground = GetStockObject(WHITE_BRUSH);
    wc.lpszClassName = "WPMBOXA";
    RegisterClass(&wc);
    me = CreateWindow("WPMBOXA", "WPMBOX", WS_OVERLAPPEDWINDOW,
                      20, 40, 400, 300, 0, 0, inst, NULL);
    ShowWindow(me, show);
    WinExec("WPMBOXB.EXE", SW_SHOWNORMAL);
    SetTimer(me, 1, 300, NULL);

    while (GetMessage(&m, 0, 0, 0)) {
        TranslateMessage(&m);
        DispatchMessage(&m);
    }
    return m.wParam;
}
