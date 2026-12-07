/* vesapx.c - WIN16 fixture (SPEC.md 120.19): what a Windows 3.x program reads
 * back from the SCREEN - GetPixel, a screen-to-bitmap BitBlt, a raster
 * operation whose destination is the screen, and transparent text cut by a
 * clip edge - on a display whose save format is not the planar one.
 *
 * It draws sixteen stripes, one in each of Windows' sixteen colours, and
 * checks each answer by GetPixel at a stripe's inside and at a byte column's
 * edge; copies the stripes into a bitmap (checked through the memory DC);
 * puts a white bitmap onto a copy of them with SRCINVERT (every colour
 * becomes its complement) and a half black, half white monochrome one with
 * SRCAND; and writes transparent text through a clip rectangle that cuts its
 * only chunk. Every check is a name in the verdict; the LAMP at the client's
 * origin is a 32 x 32 block, green when none failed and red when one did, so
 * tests/win16vesa.py reads the verdict off the glass; the stripes stay as
 * drawn for it to read the raster operations' pixels off as well.
 *
 * Client layout (device pixels): lamp 0,0 32x32; stripes at y 40 (the
 * original), 60 (SRCINVERT's), 80 (SRCAND's), each 16 wide x 16 high, one
 * colour in the order of os8088's sixteen; the text band at y 104.
 */
#include <windows.h>
#include <string.h>
#include "restxt.h"

static char res[128];

static void check(int ok, const char *tag)
{
    if (!ok) {
        if (res[0] == 0)
            lstrcpy(res, "VESAPX failed:");
        if (lstrlen(res) < sizeof(res) - 14) {
            lstrcat(res, " ");
            lstrcat(res, tag);
        }
    }
}

/* Windows' sixteen in os8088's order: index bit 0 blue, 1 green, 2 red, 3
 * intensity - so index i's complement is 15 - i */
static const COLORREF pal[16] = {
    RGB(0, 0, 0), RGB(0, 0, 128), RGB(0, 128, 0), RGB(0, 128, 128),
    RGB(128, 0, 0), RGB(128, 0, 128), RGB(128, 128, 0), RGB(192, 192, 192),
    RGB(128, 128, 128), RGB(0, 0, 255), RGB(0, 255, 0), RGB(0, 255, 255),
    RGB(255, 0, 0), RGB(255, 0, 255), RGB(255, 255, 0), RGB(255, 255, 255)
};

LRESULT __export CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    if (msg == WM_DESTROY) {
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProc(hwnd, msg, wp, lp);
}

static HDC dc;

static void stripes(int y)
{
    static RECT r;
    HBRUSH b;
    int i;

    for (i = 0; i < 16; i++) {
        SetRect(&r, i * 16, y, i * 16 + 16, y + 16);
        b = CreateSolidBrush(pal[i]);
        FillRect(dc, &r, b);
        DeleteObject(b);
    }
}

int PASCAL WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show)
{
    static WNDCLASS wc;
    static MSG msg;
    static RECT r;
    static BYTE half[16 * 2 * 1];       /* 16 rows of 16 px (2 bytes) */
    HWND hwnd;
    HBRUSH b;
    HDC mem;
    HBITMAP bm, mono, old;
    int i, y, n, ink, yel;

    wc.lpfnWndProc = WndProc;
    wc.hInstance = inst;
    wc.hbrBackground = GetStockObject(WHITE_BRUSH);
    wc.lpszClassName = "VesaPx";
    RegisterClass(&wc);
    hwnd = CreateWindow("VesaPx", "VESAPX", WS_OVERLAPPEDWINDOW | WS_VISIBLE,
                        20, 20, 300, 220, NULL, NULL, inst, NULL);
    ShowWindow(hwnd, SW_SHOW);
    UpdateWindow(hwnd);
    dc = GetDC(hwnd);

    /* --- GetPixel on the screen: each stripe, inside and at its edge --- */
    stripes(40);
    for (i = 0; i < 16; i++) {
        check(GetPixel(dc, i * 16 + 8, 48) == pal[i], "pix");
        check(GetPixel(dc, i * 16 + 1, 41) == pal[i], "pixedge");
        check(GetPixel(dc, i * 16 + 15, 55) == pal[i], "pixend");
    }
    check(GetPixel(dc, 200, 10) == RGB(255, 255, 255), "pixwhite");

    /* --- the screen into a bitmap --- */
    mem = CreateCompatibleDC(dc);
    bm = CreateCompatibleBitmap(dc, 256, 16);
    old = SelectObject(mem, bm);
    PatBlt(mem, 0, 0, 256, 16, BLACKNESS);
    BitBlt(mem, 0, 0, 256, 16, dc, 0, 40, SRCCOPY);
    for (i = 0; i < 16; i++)
        check(GetPixel(mem, i * 16 + 5, 7) == pal[i], "scr2bm");

    /* --- a raster operation on the screen: SRCINVERT with white --- */
    stripes(60);
    SelectObject(mem, old);
    DeleteObject(bm);
    bm = CreateCompatibleBitmap(dc, 256, 16);
    old = SelectObject(mem, bm);
    PatBlt(mem, 0, 0, 256, 16, WHITENESS);
    BitBlt(dc, 0, 60, 256, 16, mem, 0, 0, SRCINVERT);
    for (i = 0; i < 16; i++) {
        check(GetPixel(dc, i * 16 + 3, 62) == pal[15 - i], "invert");
        check(GetPixel(dc, i * 16 + 12, 74) == pal[15 - i], "invertb");
    }

    /* --- SRCAND with a monochrome bitmap, left half 0, right half 1 --- */
    stripes(80);
    for (i = 0; i < 16; i++) {
        half[i * 2] = 0x00;
        half[i * 2 + 1] = 0xFF;
    }
    mono = CreateBitmap(16, 16, 1, 1, half);
    SelectObject(mem, mono);
    for (i = 0; i < 16; i++)
        BitBlt(dc, i * 16, 80, 16, 16, mem, 0, 0, SRCAND);
    for (i = 0; i < 16; i++) {
        check(GetPixel(dc, i * 16 + 3, 85) == RGB(0, 0, 0), "andblack");
        check(GetPixel(dc, i * 16 + 12, 85) == pal[i], "andkeep");
    }
    SelectObject(mem, old);
    DeleteObject(mono);
    DeleteObject(bm);
    DeleteDC(mem);

    /* --- transparent text through a clip rectangle that cuts its chunk --- */
    SetRect(&r, 0, 100, 128, 124);
    b = CreateSolidBrush(RGB(255, 255, 0));
    FillRect(dc, &r, b);
    DeleteObject(b);
    IntersectClipRect(dc, 3, 102, 13, 122);
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, RGB(0, 0, 0));
    TextOut(dc, 0, 102, "HHHH", 4);
    ink = yel = 0;
    for (y = 102; y < 122; y++)
        for (n = 3; n < 13; n++) {
            COLORREF c = GetPixel(dc, n, y);
            if (c == RGB(0, 0, 0))
                ink++;
            if (c == RGB(255, 255, 0))
                yel++;
        }
    check(ink > 8, "xparink");              /* the cut chunk's ink... */
    check(yel > 20, "xparbg");              /* ...and the ground it left */
    SelectClipRgn(dc, NULL);

    /* --- the lamp: green if every check held --- */
    SetRect(&r, 0, 0, 32, 32);
    b = CreateSolidBrush(res[0] ? RGB(255, 0, 0) : RGB(0, 255, 0));
    FillRect(dc, &r, b);
    DeleteObject(b);
    TextOut(dc, 40, 4, res[0] ? res : "VESAPX OK", res[0] ? lstrlen(res) : 9);
    ReleaseDC(hwnd, dc);
    restxt(inst, "VESAPX.TXT", res[0] ? res : "VESAPX OK");

    while (GetMessage(&msg, NULL, 0, 0)) {
        TranslateMessage(&msg);
        DispatchMessage(&msg);
    }
    return 0;
}
