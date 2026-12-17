/* wpkey.c - WIN16 fixture (SPEC.md 124.34.4.18-19): WordPerfect 5.2 for
 * Windows' input path.
 *
 * PeekMessage with a filter answers the first message that passes it,
 * wherever it is in the queue, and PM_REMOVE takes that one: a WM_KEYDOWN
 * filter is FALSE when only a WM_CHAR and a WM_KEYUP wait (WordPerfect's "is
 * a key waiting?"), a WM_KEYUP filter takes the key-up from behind the
 * WM_CHAR, and a window filter passes another window's message by.
 *
 * Then the keyboard, driven by tests/win16wpkey.py: 'a' makes the program
 * busy for three seconds, without asking for a message, and Alt+F4 is
 * pressed and let go while it is. The BIOS holds the key and its shift
 * flags no longer say Alt when WIN16 reads it, but the ROM's code does: it
 * must arrive as WM_SYSKEYDOWN VK_F4 with lParam's context bit, and
 * GetKeyState(VK_MENU) must answer down while it is handled - after
 * GetAsyncKeyState(VK_MENU) answers up.
 *
 * Every check that fails is named in the message box, which
 * tests/win16wpkey.py reads; "WPKEY OK" when none does.
 */
#include <windows.h>
#include <string.h>

static char res[200];
static HWND mainw;
static int phase;               /* 0 before 'a', 1 after its wait, 2 done */

static void check(int ok, const char *tag)
{
    if (!ok) {
        strcat(res, " ");
        strcat(res, tag);
    }
}

static void wait_ms(DWORD ms)
{
    DWORD t = GetTickCount();

    while (GetTickCount() - t < ms)
        ;
}

static void report(HWND hwnd)
{
    phase = 2;
    MessageBox(hwnd, res[0] ? res : "WPKEY OK", "WPKEY", MB_OK);
    DestroyWindow(hwnd);
}

LRESULT __export CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    DWORD t;

    switch (msg) {
    case WM_CHAR:
        if (wp == 'a' && phase == 0) {
            wait_ms(3000);              /* busy: Alt+F4 comes and goes */
            phase = 1;
        }
        return 0;
    case WM_SYSKEYDOWN:
        if (wp == VK_F4 && hwnd == mainw && phase != 2) {
            check(phase == 1, "order");
            check((lp & 0x20000000L) != 0, "altbit");
            t = GetTickCount();
            while ((GetAsyncKeyState(VK_MENU) & 0x8000) &&
                   GetTickCount() - t < 3000)
                ;
            check(!(GetAsyncKeyState(VK_MENU) & 0x8000), "altup");
            check((GetKeyState(VK_MENU) & 0x8000) != 0, "syncalt");
            report(hwnd);
            return 0;
        }
        break;
    case WM_KEYDOWN:
        if (wp == VK_F4 && hwnd == mainw && phase != 2) {
            check(0, "plainf4");
            report(hwnd);
            return 0;
        }
        break;
    case WM_DESTROY:
        if (hwnd == mainw)
            PostQuitMessage(0);
        return 0;
    }
    return DefWindowProc(hwnd, msg, wp, lp);
}

int PASCAL WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show)
{
    static WNDCLASS wc;
    static MSG m;
    HWND other;

    (void)prev; (void)cmd; (void)show;
    wc.lpfnWndProc = WndProc;
    wc.hInstance = inst;
    wc.hbrBackground = GetStockObject(WHITE_BRUSH);
    wc.lpszClassName = "WpKey";
    RegisterClass(&wc);
    mainw = CreateWindow("WpKey", "WPKEY", WS_OVERLAPPEDWINDOW,
                         0, 0, 300, 200, NULL, NULL, inst, NULL);
    other = CreateWindow("WpKey", "OTHER", WS_OVERLAPPEDWINDOW,
                         0, 0, 100, 50, NULL, NULL, inst, NULL);

    /* the range: a key's WM_CHAR and WM_KEYUP, no WM_KEYDOWN */
    PostMessage(mainw, WM_CHAR, 'q', 0x00100001L);
    PostMessage(mainw, WM_KEYUP, 'Q', 0xC0100001L);
    check(!PeekMessage(&m, mainw, WM_KEYDOWN, WM_KEYDOWN, PM_NOREMOVE),
          "kdnone");
    check(PeekMessage(&m, NULL, WM_KEYUP, WM_KEYUP, PM_REMOVE) &&
          m.message == WM_KEYUP && m.wParam == 'Q', "kuget");
    check(!PeekMessage(&m, NULL, WM_KEYUP, WM_KEYUP, PM_NOREMOVE), "kugone");
    check(PeekMessage(&m, mainw, WM_CHAR, WM_CHAR, PM_REMOVE) &&
          m.message == WM_CHAR && m.wParam == 'q', "charstays");

    /* the window: another's message is passed by, and stays */
    PostMessage(mainw, WM_USER + 5, 1, 0);
    PostMessage(other, WM_USER + 6, 2, 0);
    check(PeekMessage(&m, other, 0, 0, PM_REMOVE) && m.hwnd == other &&
          m.message == WM_USER + 6 && m.wParam == 2, "hwnd");
    check(!PeekMessage(&m, other, 0, 0, PM_NOREMOVE), "hwndnone");
    check(PeekMessage(&m, mainw, WM_USER + 5, WM_USER + 5, PM_REMOVE) &&
          m.wParam == 1, "rest");
    DestroyWindow(other);

    ShowWindow(mainw, SW_SHOW);
    UpdateWindow(mainw);
    while (GetMessage(&m, NULL, 0, 0)) {
        TranslateMessage(&m);
        DispatchMessage(&m);
    }
    return 0;
}
