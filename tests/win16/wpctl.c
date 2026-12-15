/* wpctl.c - WIN16 fixture (SPEC.md 124.34.7, docs/plans/WIN16-WPWIN-PLAN.md,
 * QA run Q4-Q6): the three controls WordPerfect 5.2's Open File dialog and
 * document window draw. One window, WS_CLIPCHILDREN, with
 *   - an EDIT holding "*.* SELECTED" with all of it selected and the focus
 *     (Q4: inverted text, COLOR_HIGHLIGHTTEXT on COLOR_HIGHLIGHT);
 *   - two LISTBOXes with WS_VSCROLL and more items than show (Q5: ONE scroll
 *     bar each, inside the box's own client);
 *   - a child window "WPCTLD" with WS_VSCROLL and WS_CLIPCHILDREN, with a
 *     STATIC child, whose WM_PAINT draws text lines far longer than it is
 *     wide with TextOut (Q6: nothing paints over its scroll bar or its child).
 * The row win16wpctl reads the screen.
 */
#include <windows.h>
#include <string.h>

#define LONGLINE "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW"

LRESULT __export CALLBACK DocProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    PAINTSTRUCT ps;
    HDC dc;
    int i;

    if (msg == WM_PAINT) {
        dc = BeginPaint(hwnd, &ps);
        for (i = 0; i < 12; i++)
            TextOut(dc, 0, i * 16, LONGLINE, strlen(LONGLINE));
        EndPaint(hwnd, &ps);
        return 0;
    }
    return DefWindowProc(hwnd, msg, wp, lp);
}

LRESULT __export CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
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
    HWND me, ed, doc;
    char s[16];
    int i;

    memset(&wc, 0, sizeof wc);
    wc.lpfnWndProc = WndProc;
    wc.hInstance = inst;
    wc.hbrBackground = GetStockObject(WHITE_BRUSH);
    wc.lpszClassName = "WPCTLA";
    RegisterClass(&wc);
    wc.lpfnWndProc = DocProc;
    wc.lpszClassName = "WPCTLD";
    RegisterClass(&wc);
    me = CreateWindow("WPCTLA", "WPCTL", WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN,
                      10, 30, 460, 300, 0, 0, inst, NULL);
    ed = CreateWindow("EDIT", "*.* SELECTED", WS_CHILD | WS_VISIBLE | WS_BORDER,
                      8, 8, 200, 24, me, (HMENU)1, inst, NULL);
    for (i = 0; i < 2; i++) {
        HWND lb = CreateWindow("LISTBOX", "", WS_CHILD | WS_VISIBLE |
                               WS_BORDER | WS_VSCROLL,
                               8 + i * 120, 44, 100, 96, me,
                               (HMENU)(2 + i), inst, NULL);
        int k;
        for (k = 0; k < 20; k++) {
            s[0] = 'a' + i; s[1] = 'b'; s[2] = '0' + k / 10;
            s[3] = '0' + k % 10; s[4] = 0;
            SendMessage(lb, LB_ADDSTRING, 0, (LPARAM)(LPSTR)s);
        }
    }
    doc = CreateWindow("WPCTLD", "", WS_CHILD | WS_VISIBLE | WS_BORDER |
                       WS_VSCROLL | WS_CLIPCHILDREN, 8, 150, 200, 110,
                       me, (HMENU)4, inst, NULL);
    CreateWindow("STATIC", "KID", WS_CHILD | WS_VISIBLE | SS_CENTER, 20, 60,
                 40, 16, doc, (HMENU)5, inst, NULL);
    ShowWindow(me, show);
    UpdateWindow(me);
    SetFocus(ed);
    SendMessage(ed, EM_SETSEL, 0, MAKELPARAM(0, 12));

    while (GetMessage(&m, 0, 0, 0)) {
        TranslateMessage(&m);
        DispatchMessage(&m);
    }
    return m.wParam;
}
