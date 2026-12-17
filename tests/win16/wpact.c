/* wpact.c - WIN16 fixture (SPEC.md 124.34.4.20): the window a message box
 * leaves active, and the focus, when it is cancelled.
 *
 * WordPerfect 5.2 for Windows disables its frame itself before its "Save
 * changes?" box, so the box finds its owner disabled already. On Windows,
 * Cancel leaves the frame active and the focus in the document. On WIN16
 * nothing was activated when the box ended, the focus was left nowhere and
 * every key went to the frame.
 *
 * Four boxes, each with the focus in an edit control of this program's
 * window, each cancelled by a timer the box's own loop runs:
 *   1. the frame disabled by the program before MessageBox(frame), and
 *      enabled after it returns;
 *   2. the same, but the timer enables the frame before it cancels the box
 *      (the owner the box found disabled is enabled when the box ends);
 *   3. MessageBox(frame), which disables and enables it itself;
 *   4. MessageBox(NULL, MB_TASKMODAL), which has no owner.
 * After each, once the messages it left are handled, GetActiveWindow must
 * be the frame and, but for 1, GetFocus the edit control (this program's
 * WM_ACTIVATE puts the focus there, as most programs' do). Windows 3.1
 * activates the frame after 1 too, but while it is still disabled, so its
 * WM_ACTIVATE cannot give the focus and the focus is left nowhere: 1
 * checks the active window only.
 *
 * Every check that fails is named in the last message box, which
 * tests/win16wpact.py reads; "WPACT OK" when none does.
 */
#include <windows.h>
#include <string.h>

#define WM_RUN   (WM_USER + 0)          /* wParam: the case to run */
#define WM_CHK   (WM_USER + 1)          /* wParam: the case to check */

static char res[200];
static HWND mainw, ed;
static int cur;                 /* the case running */

static void check(int ok, const char *tag, int n)
{
    static char t[10];
    int k;

    if (!ok) {
        t[0] = ' ';
        strcpy(t + 1, tag);
        k = strlen(t);
        t[k] = (char)('0' + n);
        t[k + 1] = 0;
        strcat(res, t);
    }
}

static void runcase(HWND hwnd, int n)
{
    cur = n;
    SetFocus(ed);
    SetTimer(hwnd, 1, 500, NULL);
    if (n <= 2) {                       /* the timer enables it again in 2 */
        EnableWindow(hwnd, FALSE);
        MessageBox(hwnd, "Save changes?", "WPACT", MB_OKCANCEL);
        EnableWindow(hwnd, TRUE);
    } else if (n == 3) {
        MessageBox(hwnd, "Save changes?", "WPACT", MB_OKCANCEL);
    } else {
        MessageBox(NULL, "Save changes?", "WPACT",
                   MB_OKCANCEL | MB_TASKMODAL);
    }
    KillTimer(hwnd, 1);
    PostMessage(hwnd, WM_CHK, n, 0);
}

LRESULT __export CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    HWND box;

    switch (msg) {
    case WM_ACTIVATE:
        if (wp != WA_INACTIVE && ed)
            SetFocus(ed);
        return 0;
    case WM_TIMER:                      /* the box's loop runs it: cancel */
        KillTimer(hwnd, 1);
        if (cur == 2)
            EnableWindow(hwnd, TRUE);
        box = GetActiveWindow();
        if (box && box != hwnd)
            PostMessage(box, WM_COMMAND, IDCANCEL, 0);
        else
            check(0, "nobox", 0);
        return 0;
    case WM_RUN:
        runcase(hwnd, (int)wp);
        return 0;
    case WM_CHK:
        check(GetActiveWindow() == hwnd, "act", (int)wp);
        if (wp != 1)                    /* 3.1 leaves 1's focus nowhere */
            check(GetFocus() == ed, "foc", (int)wp);
        if (wp < 4) {
            PostMessage(hwnd, WM_RUN, wp + 1, 0);
        } else {
            MessageBox(hwnd, res[0] ? res : "WPACT OK", "WPACT", MB_OK);
            DestroyWindow(hwnd);
        }
        return 0;
    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProc(hwnd, msg, wp, lp);
}

int PASCAL WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show)
{
    static WNDCLASS wc;
    static MSG m;

    (void)prev; (void)cmd; (void)show;
    wc.lpfnWndProc = WndProc;
    wc.hInstance = inst;
    wc.hbrBackground = GetStockObject(WHITE_BRUSH);
    wc.lpszClassName = "WpAct";
    RegisterClass(&wc);
    mainw = CreateWindow("WpAct", "WPACT", WS_OVERLAPPEDWINDOW,
                         0, 0, 300, 200, NULL, NULL, inst, NULL);
    ed = CreateWindow("EDIT", "", WS_CHILD | WS_VISIBLE | WS_BORDER,
                      10, 10, 200, 24, mainw, (HMENU)1, inst, NULL);
    ShowWindow(mainw, SW_SHOW);
    UpdateWindow(mainw);
    SetFocus(ed);
    PostMessage(mainw, WM_RUN, 1, 0);
    while (GetMessage(&m, NULL, 0, 0)) {
        TranslateMessage(&m);
        DispatchMessage(&m);
    }
    return 0;
}
