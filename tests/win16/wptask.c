/* wptask.c - WIN16 fixture (SPEC.md 124.34.5, docs/plans/WIN16-WPWIN-PLAN.md):
 * what WordPerfect's WPCDLL task needs of focus and MessageBox. This program
 * shows its window and WinExecs WPTASKB.EXE, a second program in the same
 * WIN16 instance. WPTASKB creates its own top-level window hidden, shows it
 * (ShowWindow SW_SHOW) and, with no message pumped in between, asks GetFocus
 * and GetActiveWindow: on Windows 3.1 both are now ITS window, and
 * GetWindowTask of each is its own task (WordPerfect's DLL refuses a
 * message-box owner of another task). It posts what it saw to this program.
 * This program then asks the same system-wide (the window's task is
 * WPTASKB's, not its own), SetFocus/SetActiveWindow back to its own window
 * and sees them follow, and puts up a MessageBox whose second line is long
 * and whose caption is given: it must fit the box. WPTASKB, told to come to
 * the front as the box goes up, brings its window over the box (WordPerfect's
 * frame did): the box must still take the keyboard, the row presses Enter.
 *
 * Its MessageBox is "WPTASK OK" and the long line, or names each check that
 * failed; the row win16wptask reads it off the program's stack.
 */
#include <windows.h>
#include <string.h>

#define WM_BSEEN    (WM_USER + 1)       /* B -> A: wp = what B saw */
#define WM_BFRONT   (WM_USER + 2)       /* A -> B: come to the front */

#define SEE_FOCUS   1                   /* GetFocus() was B's window */
#define SEE_ACTIVE  2                   /* GetActiveWindow() was B's window */
#define SEE_FTASK   4                   /* GetWindowTask(GetFocus()) mine */
#define SEE_ATASK   8                   /* GetWindowTask(GetActiveWindow()) mine */
#define SEE_ALL     15

static char res[320];
static int fails, seen;
static HWND me, hb;
static HTASK tb;

static void check(int ok, const char *tag)
{
    if (!ok) {
        fails++;
        strcat(res, " ");
        strcat(res, tag);
    }
}

static void done(void)
{
    if (fails == 0)
        strcpy(res, "WPTASK OK\nThis second line is made long on purpose: "
               "the box has to be wide enough for it and still on the screen.");
    MessageBox(me, res, "WPTASK", MB_OK);
    PostMessage(hb, WM_CLOSE, 0, 0);
    DestroyWindow(me);
}

LRESULT __export CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    switch (msg) {
    case WM_BSEEN: {
        HWND f = GetFocus(), a = GetActiveWindow();

        hb = (HWND)lp;
        seen = wp;
        tb = GetWindowTask(hb);
        check(seen == SEE_ALL, "bsaw");
        check(tb != 0 && tb != GetCurrentTask(), "btask");
        /* system-wide: the focus and the active window are B's, whichever
         * task asks */
        check(f == hb, "gf");
        check(a == hb, "ga");
        check(GetWindowTask(f) == tb, "gft");
        /* and back: this window takes them */
        SetActiveWindow(hwnd);
        check(GetActiveWindow() == hwnd, "setact");
        SetFocus(hwnd);
        check(GetFocus() == hwnd, "setfoc");
        check(GetWindowTask(GetFocus()) == GetCurrentTask(), "mine");
        PostMessage(hb, WM_BFRONT, 0, 0);
        done();
        return 0;
    }
    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProc(hwnd, msg, wp, lp);
}

int PASCAL WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show)
{
    WNDCLASS wc;
    MSG m;
    UINT h;

    memset(&wc, 0, sizeof wc);
    wc.lpfnWndProc = WndProc;
    wc.hInstance = inst;
    wc.hbrBackground = GetStockObject(WHITE_BRUSH);
    wc.lpszClassName = "WPTASKA";
    RegisterClass(&wc);
    me = CreateWindow("WPTASKA", "WPTASK", WS_OVERLAPPEDWINDOW,
                      20, 20, 240, 120, 0, 0, inst, NULL);
    ShowWindow(me, show);

    h = WinExec("WPTASKB.EXE", SW_SHOWNORMAL);
    check(h >= 32, "winexec");
    if (h < 32)
        done();

    while (GetMessage(&m, 0, 0, 0)) {
        TranslateMessage(&m);
        DispatchMessage(&m);
    }
    return m.wParam;
}
