/* skioem.c - WIN16 fixture (SPEC.md 124.35.2, docs/plans/WIN16-SKIFREE-PLAN.md
 * wall 2): GetStockObject(OEM_FIXED_FONT) is Terminal, the display's OEM
 * font. It selects the font into its window's DC and puts what GDI answers in
 * its title:
 *   "<tmHeight> <tmAveCharWidth> <tmCharSet> <tmPitchAndFamily>
 *    <GetTextExtent of 8 characters> <GetTextFace>"
 * which on Windows 3.1's VGA is "12 8 255 48 64 Terminal" (23 characters:
 * the row reads a title from the kernel's window table, 24 at most). Its client
 * shows a line in the font. The row win16skioem reads the title.
 */
#include <windows.h>
#include <string.h>

static char line[] = "Time:  0:00:00.00";

LRESULT __export CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    PAINTSTRUCT ps;
    HDC dc;

    if (msg == WM_PAINT) {
        dc = BeginPaint(hwnd, &ps);
        SelectObject(dc, GetStockObject(OEM_FIXED_FONT));
        TextOut(dc, 4, 4, line, strlen(line));
        EndPaint(hwnd, &ps);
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
    HWND w;
    HDC dc;
    HFONT old;
    TEXTMETRIC tm;
    char face[16], s[64];

    memset(&wc, 0, sizeof wc);
    wc.lpfnWndProc = WndProc;
    wc.hInstance = inst;
    wc.hbrBackground = GetStockObject(WHITE_BRUSH);
    wc.lpszClassName = "SKIOEM";
    RegisterClass(&wc);
    w = CreateWindow("SKIOEM", "SKIOEM", WS_OVERLAPPEDWINDOW,
                     10, 40, 400, 120, 0, 0, inst, NULL);
    dc = GetDC(w);
    old = SelectObject(dc, GetStockObject(OEM_FIXED_FONT));
    GetTextMetrics(dc, &tm);
    face[0] = 0;
    GetTextFace(dc, sizeof face, face);
    wsprintf(s, "%d %d %d %d %d %s", tm.tmHeight, tm.tmAveCharWidth,
             (int)tm.tmCharSet, (int)tm.tmPitchAndFamily,
             LOWORD(GetTextExtent(dc, "MMMMiiii", 8)), (LPSTR)face);
    SelectObject(dc, old);
    ReleaseDC(w, dc);
    SetWindowText(w, s);
    ShowWindow(w, show);
    UpdateWindow(w);
    while (GetMessage(&m, 0, 0, 0)) {
        TranslateMessage(&m);
        DispatchMessage(&m);
    }
    return m.wParam;
}
