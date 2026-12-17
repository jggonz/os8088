/* wpusr.c - WIN16 fixture (SPEC.md 124.34.3): the USER, KEYBOARD, KERNEL and
 * GDI spooler calls WordPerfect 5.2 for Windows imports that WIN16 lacked.
 *
 * GetSysModalWindow answers 0; IsCharLower tells a-z and the lower-case ANSI
 * letters from capitals, digits and the division sign; ToAscii gives the US
 * layout's character for a virtual key under Shift, Caps Lock and Ctrl (and
 * none for a function key); GetMenuCheckMarkDimensions answers 8 by 10 and
 * SetMenuItemBitmaps TRUE; LocalFlags of a fresh block is 0; FindAtom finds
 * what AddAtom added, in any case, and not a name never added; GetAtomHandle
 * answers a live atom and 0 for a number that is none; UnregisterClass is
 * FALSE while a window of the class lives and TRUE after, once; SetParent
 * moves a child between parents, answers the old one, and answers 0 for a
 * top-level window, a NULL parent and a loop; the spooler (OpenJob...
 * EndSpoolPage) fails the way Windows' does with no printer: SP_ERROR, and
 * WriteDialog IDCANCEL.
 *
 * Every check that fails is named in the message box, which
 * tests/win16wpusr.py reads; "WPUSR OK" when none does.
 */
#include <windows.h>
#include <string.h>

short WINAPI OpenJob(LPSTR, LPSTR, HDC);
short WINAPI WriteSpool(short, LPSTR, short);
short WINAPI WriteDialog(short, LPSTR, short);
short WINAPI CloseJob(short);
short WINAPI DeleteJob(short, short);
short WINAPI StartSpoolPage(short);
short WINAPI EndSpoolPage(short);

static char res[300];
static HWND mainw;

static void check(int ok, const char *tag)
{
    if (!ok) {
        strcat(res, " ");
        strcat(res, tag);
    }
}

LRESULT __export CALLBACK WndProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    if (msg == WM_DESTROY && hwnd == mainw) {   /* only the main window's */
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProc(hwnd, msg, wp, lp);
}

static int asc(UINT vk, int shift, int ctrl, int caps, int *ch)
{
    static BYTE st[256];
    static DWORD out;
    int n;

    memset(st, 0, sizeof st);
    st[VK_SHIFT] = shift ? 0x80 : 0;
    st[VK_CONTROL] = ctrl ? 0x80 : 0;
    st[VK_CAPITAL] = caps ? 1 : 0;
    out = 0;
    n = ToAscii(vk, 0, st, &out, 0);
    *ch = (int)(out & 0xFF);
    return n;
}

int PASCAL WinMain(HINSTANCE inst, HINSTANCE prev, LPSTR cmd, int show)
{
    static WNDCLASS wc;
    HWND a, p1, p2, c, w;
    HMENU m;
    HLOCAL h;
    ATOM at;
    DWORD d;
    int ch;

    (void)prev; (void)cmd; (void)show;
    wc.lpfnWndProc = WndProc;
    wc.hInstance = inst;
    wc.hbrBackground = GetStockObject(WHITE_BRUSH);
    wc.lpszClassName = "WpUsr";
    RegisterClass(&wc);
    a = CreateWindow("WpUsr", "WPUSR", WS_OVERLAPPEDWINDOW,
                     0, 0, 300, 200, NULL, NULL, inst, NULL);
    mainw = a;

    /* USER */
    check(GetSysModalWindow() == NULL, "sysmodal");
    check(IsCharLower('a') && IsCharLower('z') && IsCharLower((char)0xE9) &&
          IsCharLower((char)0xDF) && IsCharLower((char)0xFF), "lower");
    check(!IsCharLower('A') && !IsCharLower('5') && !IsCharLower((char)0xC9) &&
          !IsCharLower((char)0xF7) && !IsCharLower(' '), "notlower");
    d = GetMenuCheckMarkDimensions();
    check(LOWORD(d) == 8 && HIWORD(d) == 10, "checkdim");
    m = CreateMenu();
    AppendMenu(m, MF_STRING, 100, "Item");
    check(SetMenuItemBitmaps(m, 0, MF_BYPOSITION, NULL, NULL) == TRUE, "mbmp");
    DestroyMenu(m);

    /* KEYBOARD: ToAscii, the US layout */
    check(asc('A', 0, 0, 0, &ch) == 1 && ch == 'a', "ta_a");
    check(asc('A', 1, 0, 0, &ch) == 1 && ch == 'A', "ta_A");
    check(asc('A', 0, 0, 1, &ch) == 1 && ch == 'A', "ta_caps");
    check(asc('A', 1, 0, 1, &ch) == 1 && ch == 'a', "ta_capsshift");
    check(asc('C', 0, 1, 0, &ch) == 1 && ch == 3, "ta_ctrl");
    check(asc('1', 0, 0, 0, &ch) == 1 && ch == '1', "ta_1");
    check(asc('1', 1, 0, 0, &ch) == 1 && ch == '!', "ta_bang");
    check(asc(0xBA, 0, 0, 0, &ch) == 1 && ch == ';', "ta_semi");
    check(asc(0xBA, 1, 0, 0, &ch) == 1 && ch == ':', "ta_colon");
    check(asc(VK_RETURN, 0, 0, 0, &ch) == 1 && ch == 13, "ta_cr");
    check(asc(VK_SPACE, 0, 0, 0, &ch) == 1 && ch == ' ', "ta_sp");
    check(asc(VK_NUMPAD5, 0, 0, 0, &ch) == 1 && ch == '5', "ta_pad");
    check(asc(VK_F1, 0, 0, 0, &ch) == 0, "ta_f1");
    check(asc(VK_LEFT, 0, 0, 0, &ch) == 0, "ta_left");

    /* KERNEL */
    h = LocalAlloc(LMEM_MOVEABLE, 16);
    check(h != NULL && LocalFlags(h) == 0, "lflags");
    if (h)
        LocalFree(h);
    at = AddAtom("WpUsrAtom");
    check(at != 0, "addatom");
    check(FindAtom("WpUsrAtom") == at, "findatom");
    check(FindAtom("WPUSRATOM") == at, "findcase");
    check(FindAtom("NoSuchWpAtom") == 0, "findnone");
    check(GetAtomHandle(at) != NULL, "atomhandle");
    check(GetAtomHandle(0x1234) == NULL, "atomhandle0");
    DeleteAtom(at);

    /* UnregisterClass */
    memset(&wc, 0, sizeof wc);
    wc.lpfnWndProc = WndProc;
    wc.hInstance = inst;
    wc.lpszClassName = "WpUsr1";
    check(RegisterClass(&wc) != 0, "reg1");
    w = CreateWindow("WpUsr1", "W", WS_CHILD, 0, 0, 10, 10, a, NULL, inst, NULL);
    check(w != NULL, "mkw");
    check(UnregisterClass("WpUsr1", inst) == FALSE, "unreg_busy");
    DestroyWindow(w);
    check(UnregisterClass("WpUsr1", inst) == TRUE, "unreg");
    check(UnregisterClass("WpUsr1", inst) == FALSE, "unreg_again");
    check(RegisterClass(&wc) != 0, "rereg");
    check(UnregisterClass("NoSuchClass", inst) == FALSE, "unreg_none");
    check(UnregisterClass("WpUsr1", inst) == TRUE, "unreg2");

    /* SetParent */
    p1 = CreateWindow("WpUsr", "P1", WS_CHILD | WS_VISIBLE, 0, 0, 100, 80, a, NULL, inst, NULL);
    p2 = CreateWindow("WpUsr", "P2", WS_CHILD | WS_VISIBLE, 100, 0, 100, 80, a, NULL, inst, NULL);
    c = CreateWindow("WpUsr", "C", WS_CHILD | WS_VISIBLE, 5, 5, 20, 20, p1, NULL, inst, NULL);
    check(GetParent(c) == p1, "gp0");
    check(SetParent(c, p2) == p1, "sp_old");
    check(GetParent(c) == p2, "sp_new");
    check(SetParent(c, p2) == p2, "sp_same");
    check(SetParent(p2, c) == NULL && GetParent(p2) == a, "sp_loop");
    check(SetParent(c, c) == NULL && GetParent(c) == p2, "sp_self");
    check(SetParent(c, NULL) == NULL && GetParent(c) == p2, "sp_null");
    check(SetParent(a, p2) == NULL, "sp_top");
    check(SetParent(c, a) == p2 && GetParent(c) == a, "sp_top2");

    /* the spooler: no printing */
    check(OpenJob("LPT1", "WpUsr", 0) == -1, "openjob");
    check(WriteSpool(1, "x", 1) == -1, "writespool");
    check(WriteDialog(1, "x", 1) == IDCANCEL, "writedlg");
    check(CloseJob(1) == -1, "closejob");
    check(DeleteJob(1, 0) == -1, "deletejob");
    check(StartSpoolPage(1) == -1, "startpage");
    check(EndSpoolPage(1) == -1, "endpage");

    MessageBox(a, res[0] ? res : "WPUSR OK", "WPUSR", MB_OK);
    DestroyWindow(a);
    return 0;
}
