/* vesadib.c - WIN16 fixture (SPEC.md 120.26): 256-colour and 24-bit DIBs put on
 * the screen with SetDIBitsToDevice, which on a 1024x768x16 VESA desktop are
 * drawn in their own colours through OSAPI_GFX_BLITD and everywhere else draw
 * nothing and answer 0.
 *
 * Client layout (device pixels): lamp 0,0 32x32 (green when every call
 * answered all its rows or none of them - the same program runs on both
 * desktops); DIB1 at 0,40, 8 bits, 256 x 32, stored row r (0 = the bottom),
 * column x = palette index (x + r*8) & 255, entry i = RGB(i, 255-i, i*5);
 * DIB2 at 0,80, 24 bits, 64 x 16, stored row r, column x = RGB(x*4, r*16, 128);
 * DIB3 at 96,80: 32 x 16 of DIB1's bits from xSrc 100, ySrc 0.
 * A second window sits over client x 110.., y about 20..120: the right of DIB1 and
 * the right part of DIB3 (DIB2 and DIB1's left 110 columns are clear).
 */
#include <windows.h>
#include <string.h>
#include "restxt.h"

static char res[64];

static void check(int ok, const char *tag)
{
    if (!ok) {
        if (res[0] == 0)
            lstrcpy(res, "VESADIB failed:");
        if (lstrlen(res) < sizeof(res) - 8) {
            lstrcat(res, " ");
            lstrcat(res, tag);
        }
    }
}

LRESULT __export CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    if (msg == WM_DESTROY) {
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProc(hwnd, msg, wp, lp);
}

typedef struct {
    BITMAPINFOHEADER h;
    RGBQUAD pal[256];
} DIB8;

static DIB8 d8;
static BITMAPINFOHEADER d24;
static BYTE bits8[256 * 32];
static BYTE bits24[192 * 16];

int PASCAL WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show)
{
    static WNDCLASS wc;
    static MSG msg;
    static RECT r;
    HWND hwnd, cover;
    HBRUSH b;
    HDC dc;
    RECT wr;
    int i, x, y, n1, n2, n3;

    wc.lpfnWndProc = WndProc;
    wc.hInstance = inst;
    wc.hbrBackground = GetStockObject(WHITE_BRUSH);
    wc.lpszClassName = "VesaDib";
    RegisterClass(&wc);
    hwnd = CreateWindow("VesaDib", "VESADIB", WS_OVERLAPPEDWINDOW | WS_VISIBLE,
                        20, 20, 300, 220, NULL, NULL, inst, NULL);
    ShowWindow(hwnd, SW_SHOW);
    UpdateWindow(hwnd);
    GetWindowRect(hwnd, &wr);           /* the desktop places a window itself */
    cover = CreateWindow("VesaDib", "COVER", WS_OVERLAPPEDWINDOW | WS_VISIBLE,
                         wr.left + 110, wr.top + 40, 200, 100, NULL, NULL, inst, NULL);
    ShowWindow(cover, SW_SHOW);
    UpdateWindow(cover);

    d8.h.biSize = sizeof(BITMAPINFOHEADER);
    d8.h.biWidth = 256;
    d8.h.biHeight = 32;
    d8.h.biPlanes = 1;
    d8.h.biBitCount = 8;
    d8.h.biCompression = BI_RGB;
    d8.h.biClrUsed = 256;
    for (i = 0; i < 256; i++) {
        d8.pal[i].rgbRed = (BYTE)i;
        d8.pal[i].rgbGreen = (BYTE)(255 - i);
        d8.pal[i].rgbBlue = (BYTE)(i * 5);
    }
    for (y = 0; y < 32; y++)
        for (x = 0; x < 256; x++)
            bits8[y * 256 + x] = (BYTE)(x + y * 8);
    d24.biSize = sizeof(BITMAPINFOHEADER);
    d24.biWidth = 64;
    d24.biHeight = 16;
    d24.biPlanes = 1;
    d24.biBitCount = 24;
    d24.biCompression = BI_RGB;
    for (y = 0; y < 16; y++)
        for (x = 0; x < 64; x++) {
            bits24[y * 192 + x * 3] = 128;              /* blue  */
            bits24[y * 192 + x * 3 + 1] = (BYTE)(y * 16);   /* green */
            bits24[y * 192 + x * 3 + 2] = (BYTE)(x * 4);    /* red   */
        }

    dc = GetDC(hwnd);
    n1 = SetDIBitsToDevice(dc, 0, 40, 256, 32, 0, 0, 0, 32, bits8,
                           (BITMAPINFO FAR *)&d8, DIB_RGB_COLORS);
    n2 = SetDIBitsToDevice(dc, 0, 80, 64, 16, 0, 0, 0, 16, bits24,
                           (BITMAPINFO FAR *)&d24, DIB_RGB_COLORS);
    n3 = SetDIBitsToDevice(dc, 96, 80, 32, 16, 100, 0, 0, 32, bits8,
                           (BITMAPINFO FAR *)&d8, DIB_RGB_COLORS);
    check((n1 == 32 && n2 == 16 && n3 == 16) || (n1 == 0 && n2 == 0 && n3 == 0),
          "rows");
    SetRect(&r, 0, 0, 32, 32);
    b = CreateSolidBrush(res[0] ? RGB(255, 0, 0) : RGB(0, 255, 0));
    FillRect(dc, &r, b);
    DeleteObject(b);
    ReleaseDC(hwnd, dc);
    restxt(inst, "VESADIB.TXT", res[0] ? res : (n1 ? "VESADIB DEPTH" : "VESADIB SIXTEEN"));

    while (GetMessage(&msg, NULL, 0, 0)) {
        TranslateMessage(&msg);
        DispatchMessage(&msg);
    }
    return 0;
}
