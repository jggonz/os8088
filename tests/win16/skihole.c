/* skihole.c - WIN16 fixture (SPEC.md 124.35.1, docs/plans/WIN16-SKIFREE-PLAN.md
 * wall 1): a child inside a WS_CLIPCHILDREN window is a hole in the window's
 * DC. Two top-level windows, one at a time, each WS_CLIPCHILDREN with one
 * child in the middle of its client, which paints itself white with a black
 * frame:
 *   - SKIHOLEA's class is CS_OWNDC (SkiFree's frame);
 *   - SKIHOLEB's is not: its GetDC is the shared DC.
 * Once a window is shown and painted, it is drawn over OUTSIDE WM_PAINT,
 * through GetDC: PatBlt BLACKNESS over the whole client, a BitBlt of a black
 * memory bitmap across the child, a TextOut and a white LineTo through it,
 * and its title gets " DRAWN". Enter on SKIHOLEA closes it and opens
 * SKIHOLEB. On Windows the children stay white; WIN16's one-rectangle clip
 * painted over them. The row win16skihole reads the screen.
 */
#include <windows.h>
#include <string.h>

LRESULT __export CALLBACK KidProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    PAINTSTRUCT ps;
    RECT r;
    HDC dc;

    if (msg == WM_PAINT) {
        dc = BeginPaint(hwnd, &ps);
        GetClientRect(hwnd, &r);
        FillRect(dc, &r, GetStockObject(WHITE_BRUSH));
        FrameRect(dc, &r, GetStockObject(BLACK_BRUSH));
        EndPaint(hwnd, &ps);
        return 0;
    }
    return DefWindowProc(hwnd, msg, wp, lp);
}

static HINSTANCE inst_;
static HWND cur;
static int phase;
static DWORD t0;
static HWND make(int which);

LRESULT __export CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    if (msg == WM_KEYDOWN && wp == VK_RETURN && phase == 0 && t0 == 0) {
        phase = 1;
        cur = 0;                        /* its WM_DESTROY does not quit */
        DestroyWindow(hwnd);
        cur = make(1);
        return 0;
    }
    if (msg == WM_DESTROY) {
        if (phase == 1 && hwnd != cur)
            return 0;
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProc(hwnd, msg, wp, lp);
}

static void overdraw(HWND w)
{
    HDC dc, mdc;
    HBITMAP bm, old;
    RECT r;

    GetClientRect(w, &r);
    dc = GetDC(w);
    PatBlt(dc, 0, 0, r.right, r.bottom, BLACKNESS);
    mdc = CreateCompatibleDC(dc);
    bm = CreateCompatibleBitmap(dc, 200, 40);
    old = SelectObject(mdc, bm);
    PatBlt(mdc, 0, 0, 200, 40, BLACKNESS);
    BitBlt(dc, 20, 60, 200, 40, mdc, 0, 0, SRCCOPY);
    SelectObject(mdc, old);
    DeleteObject(bm);
    DeleteDC(mdc);
    TextOut(dc, 10, 70, "WWWWWWWWWWWWWWWWWWWWWWWWWW", 26);
    SelectObject(dc, GetStockObject(WHITE_PEN));
    MoveTo(dc, 0, 80);
    LineTo(dc, r.right, 80);
    ReleaseDC(w, dc);
}

static HWND make(int which)
{
    HWND w;

    w = CreateWindow(which ? "SKIHOLEB" : "SKIHOLEA",
                     which ? "SKIHOLEB" : "SKIHOLEA",
                     WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN,
                     10, 40, 260, 180, 0, 0, inst_, NULL);
    CreateWindow("SKIKID", "", WS_CHILD | WS_VISIBLE, 80, 40, 80, 60,
                 w, (HMENU)1, inst_, NULL);
    ShowWindow(w, SW_SHOWNORMAL);
    UpdateWindow(w);
    t0 = GetTickCount();                /* let every paint finish first */
    return w;
}

int PASCAL WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show)
{
    WNDCLASS wc;
    MSG m;

    inst_ = inst;
    memset(&wc, 0, sizeof wc);
    wc.lpfnWndProc = WndProc;
    wc.hInstance = inst;
    wc.hbrBackground = GetStockObject(WHITE_BRUSH);
    wc.style = CS_OWNDC;
    wc.lpszClassName = "SKIHOLEA";
    RegisterClass(&wc);
    wc.style = 0;
    wc.lpszClassName = "SKIHOLEB";
    RegisterClass(&wc);
    wc.lpfnWndProc = KidProc;
    wc.lpszClassName = "SKIKID";
    RegisterClass(&wc);
    cur = make(0);
    for (;;) {
        if (PeekMessage(&m, 0, 0, 0, PM_REMOVE)) {
            if (m.message == WM_QUIT)
                return m.wParam;
            TranslateMessage(&m);
            DispatchMessage(&m);
        } else if (t0 && GetTickCount() - t0 > 1500) {
            t0 = 0;
            overdraw(cur);
            SetWindowText(cur, phase ? "SKIHOLEB DRAWN" : "SKIHOLEA DRAWN");
        }
    }
}
