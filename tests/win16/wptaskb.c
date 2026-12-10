/* wptaskb.c - WIN16 fixture (SPEC.md 124.34.5): the program WPTASK.EXE
 * starts. It creates its top-level window hidden, shows it with
 * ShowWindow(SW_SHOW) and at once - no message pumped - reads GetFocus and
 * GetActiveWindow, as WordPerfect's WPCDLL does before it picks a
 * message-box owner. It posts WPTASK what it saw and pumps until closed;
 * told to, it brings its window to the front (over WPTASK's MessageBox).
 */
#include <windows.h>
#include <string.h>

#define WM_BSEEN    (WM_USER + 1)
#define WM_BFRONT   (WM_USER + 2)

LRESULT __export CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    if (msg == WM_BFRONT) {
        BringWindowToTop(hwnd);
        return 0;
    }
    if (msg == WM_DESTROY) {
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProc(hwnd, msg, wp, lp);
}

int PASCAL WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show)
{
    WNDCLASS wc;
    MSG m;
    HWND me, a, f, g;
    WPARAM seen = 0;

    memset(&wc, 0, sizeof wc);
    wc.lpfnWndProc = WndProc;
    wc.hInstance = inst;
    wc.hbrBackground = GetStockObject(WHITE_BRUSH);
    wc.lpszClassName = "WPTASKB";
    RegisterClass(&wc);
    me = CreateWindow("WPTASKB", "WPTASKB", WS_OVERLAPPEDWINDOW,
                      60, 60, 240, 120, 0, 0, inst, NULL);
    ShowWindow(me, SW_SHOW);
    f = GetFocus();
    g = GetActiveWindow();
    if (f == me)
        seen |= 1;
    if (g == me)
        seen |= 2;
    if (f && GetWindowTask(f) == GetCurrentTask())
        seen |= 4;
    if (g && GetWindowTask(g) == GetCurrentTask())
        seen |= 8;
    a = FindWindow("WPTASKA", NULL);
    PostMessage(a, WM_BSEEN, seen, (LPARAM)me);

    while (GetMessage(&m, 0, 0, 0)) {
        TranslateMessage(&m);
        DispatchMessage(&m);
    }
    return m.wParam;
}
