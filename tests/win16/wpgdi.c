/* wpgdi.c - WIN16 fixture (SPEC.md 124.34.2): the GDI calls WordPerfect 5.2
 * for Windows imports that WIN16 lacked.
 *
 * On the window's DC, in a 64 x 48 corner that is copied into a memory DC's
 * bitmap and read back through GetDIBits (which answers the same on Windows
 * as under WIN16): GetRgnBox, OffsetRgn, FrameRgn, InvertRgn, the box of
 * CreateRoundRectRgn and CreatePolyPolygonRgn, GetClipRgn after a
 * SelectClipRgn, PolyPolygon, and CreateDIBPatternBrush with a 1bpp pattern
 * that is all one colour (WIN16's brush is a colour, not a pattern); then
 * GetBkMode, GetMapMode and GetPolyFillMode before and after their Set's,
 * SetMapperFlags, SetPaletteEntries read back by GetPaletteEntries, and
 * ResetDC, whose answer is shown and not judged (Windows refuses a display
 * DC; WIN16 answers the DC).
 *
 * Every check that fails is named in the message box, which
 * tests/win16wpgdi.py reads; "WPGDI OK" when none does.
 */
#include <windows.h>
#include <string.h>
#include "restxt.h"

/* the two the compiler's windows.h and import library lack: imported by
 * ordinal (tests/win16/wpgdi.wlk), as WordPerfect does */
HRGN FAR PASCAL GetClipRgn(HDC);
HDC FAR PASCAL ResetDC(HDC, const void FAR *);

#define W 64
#define H 48
#define STRIDE 32                       /* 64 pixels at 4 bits, to dwords */

static char res[256];
static struct { BITMAPINFOHEADER h; RGBQUAD c[16]; } bi;
static BYTE bits[STRIDE * H];
static HDC mem;
static HBITMAP bm, old;

static void check(int ok, const char *tag)
{
    if (!ok) {
        if (res[0] == 0)
            lstrcpy(res, "WPGDI failed:");
        if (lstrlen(res) < sizeof(res) - 12) {
            lstrcat(res, " ");
            lstrcat(res, tag);
        }
    }
}

/* the window DC's 64 x 48 corner, into the bitmap and out as a 4bpp DIB */
static void snap(HDC dc)
{
    BitBlt(mem, 0, 0, W, H, dc, 0, 0, SRCCOPY);
    memset(&bi, 0, sizeof(bi));
    bi.h.biSize = sizeof(BITMAPINFOHEADER);
    bi.h.biWidth = W;
    bi.h.biHeight = H;
    bi.h.biPlanes = 1;
    bi.h.biBitCount = 4;
    SelectObject(mem, old);
    GetDIBits(dc, bm, 0, H, bits, (BITMAPINFO FAR *)&bi, DIB_RGB_COLORS);
    SelectObject(mem, bm);
}

static COLORREF pix(int x, int y)
{
    BYTE b = bits[(H - 1 - y) * STRIDE + x / 2];
    int i = (x & 1) ? (b & 15) : (b >> 4);
    return RGB(bi.c[i].rgbRed, bi.c[i].rgbGreen, bi.c[i].rgbBlue);
}

#define BLACK RGB(0, 0, 0)
#define WHITE RGB(255, 255, 255)
#define RED   RGB(255, 0, 0)
#define BLUE  RGB(0, 0, 255)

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
    static WNDCLASS wc;
    static RECT rc;
    static POINT sq[8] = { {2, 34}, {12, 34}, {12, 44}, {2, 44},
                           {20, 34}, {30, 34}, {30, 44}, {20, 44} };
    static int cnt[2] = { 4, 4 };
    static int tcnt[2] = { 3, 3 };
    static POINT tri[6] = { {0, 0}, {10, 0}, {0, 10},
                            {30, 20}, {40, 20}, {30, 30} };
    static struct { WORD ver, n; PALETTEENTRY e[4]; } lp4;
    static PALETTEENTRY pe[2], back[2];
    HWND hwnd;
    HDC dc;
    HBRUSH red, blue, ob;
    HPEN op;
    HRGN r1, r2, r3, r4, clip;
    HPALETTE pal;
    HGLOBAL hd;
    BYTE FAR *p;
    int t, k;

    wc.lpfnWndProc = WndProc;
    wc.hInstance = inst;
    wc.hbrBackground = GetStockObject(WHITE_BRUSH);
    wc.lpszClassName = "WpGdi";
    RegisterClass(&wc);
    hwnd = CreateWindow("WpGdi", "WPGDI", WS_OVERLAPPEDWINDOW,
                        0, 0, 300, 160, NULL, NULL, inst, NULL);
    ShowWindow(hwnd, show);
    UpdateWindow(hwnd);

    dc = GetDC(hwnd);
    mem = CreateCompatibleDC(dc);
    bm = CreateCompatibleBitmap(dc, W, H);
    old = SelectObject(mem, bm);
    red = CreateSolidBrush(RED);
    blue = CreateSolidBrush(BLUE);
    PatBlt(dc, 0, 0, W, H, WHITENESS);

    /* --- regions: the box, moved, framed, inverted --- */
    r1 = CreateRectRgn(4, 4, 20, 20);
    t = GetRgnBox(r1, &rc);
    check(t == SIMPLEREGION && rc.left == 4 && rc.top == 4
          && rc.right == 20 && rc.bottom == 20, "rgnbox");
    t = OffsetRgn(r1, 2, 3);
    GetRgnBox(r1, &rc);
    check(t == SIMPLEREGION && rc.left == 6 && rc.top == 7
          && rc.right == 22 && rc.bottom == 23, "offsetrgn");
    check(GetRgnBox(NULL, &rc) == 0 || GetRgnBox(NULL, &rc) == ERROR,
          "rgnboxbad");
    check(FrameRgn(dc, r1, red, 2, 2), "framergnret");
    r2 = CreateRectRgn(30, 4, 40, 14);
    check(InvertRgn(dc, r2), "invrgnret");
    snap(dc);
    check(pix(6, 7) == RED && pix(7, 8) == RED && pix(21, 22) == RED
          && pix(20, 10) == RED && pix(10, 22) == RED, "frame");
    check(pix(10, 12) == WHITE && pix(5, 7) == WHITE
          && pix(22, 24) == WHITE, "frameinside");
    check(pix(30, 4) == BLACK && pix(39, 13) == BLACK
          && pix(40, 14) == WHITE && pix(29, 4) == WHITE, "invert");

    /* --- the boxes of a round-cornered and a two-polygon region --- */
    r3 = CreateRoundRectRgn(44, 4, 60, 20, 6, 6);
    t = GetRgnBox(r3, &rc);
    check(t != NULLREGION && t != 0 && rc.left == 44 && rc.top == 4
          && rc.right >= 59 && rc.bottom >= 19, "roundbox");
    r4 = CreatePolyPolygonRgn(tri, tcnt, 2, ALTERNATE);
    check(r4 != NULL, "ppolyrgn");
    t = GetRgnBox(r4, &rc);
    check(t != NULLREGION && t != 0 && rc.left == 0 && rc.top == 0
          && rc.right >= 40 && rc.bottom >= 30, "ppolybox");

    /* --- the clip, selected and asked back --- */
    SelectClipRgn(dc, NULL);
    clip = CreateRectRgn(10, 10, 30, 30);
    SelectClipRgn(dc, clip);
    t = 0;
    {
        HRGN g = GetClipRgn(dc);
        if (g) {
            GetRgnBox(g, &rc);
            t = rc.left == 10 && rc.top == 10 && rc.right == 30
                && rc.bottom == 30;
        }
    }
    check(t, "getcliprgn");
    SelectClipRgn(dc, NULL);
    DeleteObject(clip);

    /* --- PolyPolygon: two squares in the brush, no pen --- */
    op = SelectObject(dc, GetStockObject(NULL_PEN));
    ob = SelectObject(dc, red);
    check(PolyPolygon(dc, sq, cnt, 2), "ppolyret");
    SelectObject(dc, ob);
    SelectObject(dc, op);

    /* --- a DIB pattern brush that is one colour: red --- */
    hd = GlobalAlloc(GMEM_MOVEABLE | GMEM_ZEROINIT,
                     sizeof(BITMAPINFOHEADER) + 8 + 8 * 4);
    p = GlobalLock(hd);
    {
        BITMAPINFOHEADER FAR *h = (BITMAPINFOHEADER FAR *)p;
        RGBQUAD FAR *q = (RGBQUAD FAR *)(p + sizeof(BITMAPINFOHEADER));

        h->biSize = sizeof(BITMAPINFOHEADER);
        h->biWidth = 8;
        h->biHeight = 8;
        h->biPlanes = 1;
        h->biBitCount = 1;
        q[0].rgbBlue = 255;             /* entry 0 blue, entry 1 red */
        q[1].rgbRed = 255;
        for (k = 0; k < 8; k++)
            p[sizeof(BITMAPINFOHEADER) + 8 + k * 4] = 0xFF;
    }
    GlobalUnlock(hd);
    ob = CreateDIBPatternBrush(hd, DIB_RGB_COLORS);
    check(ob != NULL, "dibbrush");
    SetRect(&rc, 40, 34, 56, 44);
    FillRect(dc, &rc, ob);
    snap(dc);
    check(pix(6, 38) == RED && pix(25, 38) == RED && pix(15, 38) == WHITE,
          "ppoly");
    check(pix(44, 38) == RED && pix(55, 43) == RED && pix(57, 38) == WHITE,
          "dibfill");
    DeleteObject(ob);
    GlobalFree(hd);

    /* --- the DC's modes --- */
    check(GetBkMode(dc) == OPAQUE, "bkmode0");
    SetBkMode(dc, TRANSPARENT);
    check(GetBkMode(dc) == TRANSPARENT, "bkmode1");
    SetBkMode(dc, OPAQUE);
    check(GetMapMode(dc) == MM_TEXT, "mapmode");
    check(GetPolyFillMode(dc) == ALTERNATE, "pfmode0");
    SetPolyFillMode(dc, WINDING);
    check(GetPolyFillMode(dc) == WINDING, "pfmode1");
    SetPolyFillMode(dc, ALTERNATE);
    check(SetMapperFlags(dc, 0L) == 0L, "mapper");

    /* --- a palette's entries replaced, read back --- */
    lp4.ver = 0x300;
    lp4.n = 4;
    lp4.e[0].peRed = 1;
    lp4.e[1].peGreen = 2;
    lp4.e[2].peBlue = 3;
    lp4.e[3].peRed = 4;
    pal = CreatePalette((LOGPALETTE FAR *)&lp4);
    pe[0].peRed = 10;
    pe[0].peGreen = 20;
    pe[1].peBlue = 30;
    check(SetPaletteEntries(pal, 1, 2, pe) == 2, "setpalret");
    check(GetPaletteEntries(pal, 1, 2, back) == 2
          && back[0].peRed == 10 && back[0].peGreen == 20
          && back[1].peBlue == 30, "setpalread");
    check(GetPaletteEntries(pal, 0, 1, back) == 1 && back[0].peRed == 1,
          "setpalkeep");
    DeleteObject(pal);
    ResetDC(dc, NULL);              /* shown, not judged: see above */

    DeleteObject(r1);
    DeleteObject(r2);
    DeleteObject(r3);
    DeleteObject(r4);
    DeleteObject(red);
    DeleteObject(blue);
    SelectObject(mem, old);
    DeleteDC(mem);
    DeleteObject(bm);
    ReleaseDC(hwnd, dc);

    restxt(inst, "WPGDI.TXT", res[0] ? res : "WPGDI OK");
    MessageBox(hwnd, res[0] ? res : "WPGDI OK", "WPGDI", MB_OK);
    DestroyWindow(hwnd);
    return 0;
}
