; =============================================================================
; os8088 - apps/win16/w16api.inc
;
; WHAT WIN16 EXPORTS: the Windows modules' functions, by ordinal, each a row
; and a six-byte stub (SPEC.md 124.2.1). The ordinals and argument sizes are
; tools/win16spec/'s (winevdm's, which are Wine's); a row's argument bytes
; are what the pascal callee pops, so they are the .spec's argument list
; summed: word/s_word 2, long/ptr/str/segptr/segstr 4.
;
; S2's set is what the two simplest fixtures need to reach a message box and
; exit: tests/win16/tiny16.asm and MSGBOX.EXE (Open Watcom's start-up adds
; GetVersion, GetModuleFileName, GetWinFlags, IsDBCSLeadByte and
; GetKBCodePage to MessageBox, InitTask, WaitEvent and InitApp).
; =============================================================================

W16M_KERNEL   equ 0             ; the module ids, in w16_modnames' order
W16M_USER     equ 1
W16M_GDI      equ 2
W16M_KEYBOARD equ 3
W16M_SOUND    equ 4
W16M_WIN87EM  equ 5
W16M_SHELL    equ 6
W16M_COMMDLG  equ 7             ; the system libraries (SPEC.md 124.24)
W16M_OLECLI   equ 8             ;   ...and OLE's two, which answer "not
W16M_OLESVR   equ 9             ;   available" (124.24.7)
W16M_LZEXPAND equ 10            ; an installer's two (124.24.8, 124.24.9)
W16M_VER      equ 11
W16M_SYSTEM   equ 12            ; SYSTEM.DRV's InquireSystem (124.27.1)
W16M_MMSYSTEM equ 13            ; the kern_mega arm's alone (124.32)
%ifdef PKG_MEGA
W16M_DDEML    equ 14            ; DDEML (124.25.26): after MMSYSTEM, so 13 on
%else                           ; the real-mode arm, which has no MMSYSTEM
W16M_DDEML    equ 13
%endif

w16_modnames:                   ; pascal strings, then 0
    db 6, 'KERNEL'
    db 4, 'USER'
    db 3, 'GDI'
    db 8, 'KEYBOARD'
    db 5, 'SOUND'
    db 7, 'WIN87EM'
    db 5, 'SHELL'
    db 7, 'COMMDLG'
    db 6, 'OLECLI'
    db 6, 'OLESVR'
    db 8, 'LZEXPAND'
    db 3, 'VER'
    db 6, 'SYSTEM'
%ifdef PKG_MEGA
    db 8, 'MMSYSTEM'
%endif
    db 5, 'DDEML'
    db 0

; --- the export rows ----------------------------------------------------------
; Since S14 they live in the LOADER part (SPEC.md 124.19.1): the loader and the
; census are their only readers, and each program's imports are bound into
; slots of w16_bind. A row's handler is an offset in the image or in the
; library part, and W16LIB is what tells the two apart (w16_exports, emitted
; at the end of win16.asm, after every handler is defined).
; A row is an index into seven byte columns - w16x_mod, w16x_ordl/w16x_ordh
; (the ordinal), w16x_argb, w16x_part - and a word column, w16x_proc (the handler) -
; laid out where w16_exports is emitted.

%assign W16NX 0
%macro W16EXPORT 4              ; module, ordinal, argument bytes, handler
%xdefine w16x_m_%[W16NX] %1
%xdefine w16x_o_%[W16NX] %2
%xdefine w16x_a_%[W16NX] %3
%xdefine w16x_p_%[W16NX] %4
%assign W16NX W16NX + 1
%endmacro

; --- GetProcAddress's names (SPEC.md 124.22.12) ------------------------------
; The export rows are the loader part's and it is dropped once the program
; runs, so GetProcAddress on one of WIN16's own modules finds a function in
; this list instead: a name a program asks for at run time rather than
; importing. Each is an export row above as well, whose binding win16.asm
; copies into the library part beside the name; the first ask gives it a
; bind slot, as an import's first fixup would.
%assign W16NPN 0
%macro W16PROCNAME 3            ; module, ordinal, the name as Windows spells it
%xdefine w16pn_m_%[W16NPN] %1
%xdefine w16pn_o_%[W16NPN] %2
%xdefine w16pn_s_%[W16NPN] %3
%assign W16NPN W16NPN + 1
%endmacro
W16PROCNAME W16M_KEYBOARD, 131, 'MapVirtualKey'      ; PIF Editor's hot keys
W16PROCNAME W16M_KERNEL, 310, 'LocalHandleDelta'    ; Write's, on 3.10
; Microsoft's setup engine (_MSTEST.EXE) binds every DECLARE of its script
; by name: Arcade's and Mozart's scripts name these (SPEC.md 124.22.12)
W16PROCNAME W16M_KERNEL, 3, 'GetVersion'
W16PROCNAME W16M_KERNEL, 58, 'GetProfileString'
W16PROCNAME W16M_KERNEL, 132, 'GetWinFlags'
W16PROCNAME W16M_KERNEL, 134, 'GetWindowsDirectory'
W16PROCNAME W16M_KERNEL, 135, 'GetSystemDirectory'
W16PROCNAME W16M_USER, 37, 'SetWindowText'
W16PROCNAME W16M_USER, 42, 'ShowWindow'
W16PROCNAME W16M_USER, 66, 'GetDC'
W16PROCNAME W16M_USER, 68, 'ReleaseDC'
W16PROCNAME W16M_USER, 111, 'SendMessage'
W16PROCNAME W16M_USER, 179, 'GetSystemMetrics'
W16PROCNAME W16M_GDI, 80, 'GetDeviceCaps'
W16PROCNAME W16M_GDI, 119, 'AddFontResource'
; CTL3D.DLL's start-up binds the Windows 3.1 hooks by name (SPEC.md 124.25.22)
W16PROCNAME W16M_USER, 291, 'SetWindowsHookEx'
W16PROCNAME W16M_USER, 292, 'UnhookWindowsHookEx'
W16PROCNAME W16M_USER, 293, 'CallNextHookEx'

;           module         ordinal  args  handler               the .spec line
W16EXPORT W16M_KERNEL,     3,       0,  w16k_getversion     ; GetVersion()
W16EXPORT W16M_KERNEL,     4,       6,  w16k_linit          ; LocalInit(word word word)
W16EXPORT W16M_KERNEL,     5,       4,  w16k_lalloc         ; LocalAlloc(word word)
W16EXPORT W16M_KERNEL,     6,       6,  w16k_lrealloc       ; LocalReAlloc(word word word)
W16EXPORT W16M_KERNEL,     7,       2,  w16k_lfree          ; LocalFree(word)
W16EXPORT W16M_KERNEL,     8,       2,  w16k_llock          ; LocalLock(word)
W16EXPORT W16M_KERNEL,     9,       2,  w16k_lunlock        ; LocalUnlock(word)
W16EXPORT W16M_KERNEL,     10,      2,  w16k_lsize          ; LocalSize(word)
W16EXPORT W16M_KERNEL,     11,      2,  w16k_lhandle        ; LocalHandle(word)
W16EXPORT W16M_KERNEL,     12,      2,  w16_ans0            ; LocalFlags(word): no lock count, never discardable (124.34.3)
W16EXPORT W16M_KERNEL,     13,      2,  w16k_lcompact       ; LocalCompact(word)
W16EXPORT W16M_KERNEL,     15,      6,  w16k_galloc         ; GlobalAlloc(word long)
W16EXPORT W16M_KERNEL,     16,      8,  w16k_grealloc       ; GlobalReAlloc(word long word)
W16EXPORT W16M_KERNEL,     17,      2,  w16k_gfree          ; GlobalFree(word)
W16EXPORT W16M_KERNEL,     18,      2,  w16k_glock          ; GlobalLock(word)
W16EXPORT W16M_KERNEL,     19,      2,  w16k_gunlock        ; GlobalUnlock(word)
W16EXPORT W16M_KERNEL,     20,      2,  w16k_gsize          ; GlobalSize(word)
W16EXPORT W16M_KERNEL,     21,      2,  w16k_ghandle        ; GlobalHandle(word)
W16EXPORT W16M_KERNEL,     22,      2,  w16k_gflags         ; GlobalFlags(word)
W16EXPORT W16M_KERNEL,     23,      2,  w16k_lockseg        ; LockSegment(word)
W16EXPORT W16M_KERNEL,     24,      2,  w16k_lockseg        ; UnlockSegment(word)
W16EXPORT W16M_KERNEL,     25,      4,  w16k_gcompact       ; GlobalCompact(long)
W16EXPORT W16M_KERNEL,     57,      10, w16k_getprofint     ; GetProfileInt(str str s_word)
W16EXPORT W16M_KERNEL,     58,      18, w16k_getprofstr     ; GetProfileString(str str str ptr word)
W16EXPORT W16M_KERNEL,     59,      12, w16k_writeprof      ; WriteProfileString(str str str)
W16EXPORT W16M_KERNEL,     60,      10, w16k_findres        ; FindResource(word str str)
W16EXPORT W16M_KERNEL,     61,      4,  w16k_loadres        ; LoadResource(word word)
W16EXPORT W16M_KERNEL,     62,      2,  w16k_lockres        ; LockResource(word)
W16EXPORT W16M_KERNEL,     63,      2,  w16k_freeres        ; FreeResource(word)
W16EXPORT W16M_KERNEL,     65,      4,  w16k_sizeres        ; SizeofResource(word word)
W16EXPORT W16M_KERNEL,     88,      8,  w16k_lstrcpy        ; lstrcpy(segptr str)
W16EXPORT W16M_KERNEL,     89,      8,  w16k_lstrcat        ; lstrcat(segstr str)
W16EXPORT W16M_KERNEL,     30,      2,  w16k_waitevent      ; WaitEvent(word)
W16EXPORT W16M_KERNEL,     49,      8,  w16k_getmodfn       ; GetModuleFileName(word ptr s_word)
W16EXPORT W16M_KERNEL,     50,      6,  w16k_getproc        ; GetProcAddress(word str)
W16EXPORT W16M_KERNEL,     51,      6,  w16k_mkprocinst     ; MakeProcInstance(segptr word)
W16EXPORT W16M_KERNEL,     52,      4,  w16k_freeprocinst   ; FreeProcInstance(segptr)
W16EXPORT W16M_KERNEL,     90,      4,  w16k_lstrlen        ; lstrlen(str)
W16EXPORT W16M_KERNEL,     91,      -2, w16k_inittask       ; InitTask() -register
W16EXPORT W16M_KERNEL,     127,     14, w16k_getpprofint    ; GetPrivateProfileInt(str str s_word str)
W16EXPORT W16M_KERNEL,     128,     22, w16k_getpprofstr    ; GetPrivateProfileString(str str str ptr word str)
W16EXPORT W16M_KERNEL,     129,     16, w16k_writepprof     ; WritePrivateProfileString(str str str str)
W16EXPORT W16M_KERNEL,     132,     0,  w16k_getwinflags    ; GetWinFlags()
W16EXPORT W16M_KERNEL,     207,     2,  w16k_isdbcs         ; IsDBCSLeadByte(word)
W16EXPORT W16M_KERNEL,     1,       2,  w16k_fatalexit      ; FatalExit(word)
W16EXPORT W16M_KERNEL,     115,     4,  w16k_debugstr       ; OutputDebugString(str)
W16EXPORT W16M_KERNEL,     137,     6,  w16k_fatalapp       ; FatalAppExit(word str)
W16EXPORT W16M_KERNEL,     134,     6,  w16k_windir         ; GetWindowsDirectory(ptr word)
W16EXPORT W16M_KERNEL,     135,     6,  w16k_sysdir         ; GetSystemDirectory(ptr word)
W16EXPORT W16M_KERNEL,     74,      10, w16k_openfile       ; OpenFile(str ptr word)
W16EXPORT W16M_KERNEL,     81,      2,  w16k_lclose         ; _lclose(word)
W16EXPORT W16M_KERNEL,     85,      6,  w16k_lopen          ; _lopen(str word)
W16EXPORT W16M_KERNEL,     83,      6,  w16k_lcreat         ; _lcreat(str word)
W16EXPORT W16M_KERNEL,     82,      8,  w16k_lread          ; _lread(word segptr word)
W16EXPORT W16M_KERNEL,     86,      8,  w16k_lwrite         ; _lwrite(word ptr word)
W16EXPORT W16M_KERNEL,     84,      8,  w16k_llseek         ; _llseek(word long word)
W16EXPORT W16M_KERNEL,     97,      12, w16k_tempname       ; GetTempFileName(word str word ptr)
W16EXPORT W16M_KEYBOARD,   5,       8,  w16kb_oem2ansi      ; AnsiToOem(str ptr)
W16EXPORT W16M_KEYBOARD,   4,       14, w16wp_toascii       ; ToAscii(word word ptr ptr word)
W16EXPORT W16M_KEYBOARD,   134,     10, w16kb_xlatbuf       ; AnsiToOemBuff(ptr ptr word)
W16EXPORT W16M_KEYBOARD,   135,     10, w16kb_xlatbuf       ; OemToAnsiBuff(ptr ptr word)
W16EXPORT W16M_USER,       100,     12, w16u_dlgdirlist     ; DlgDirList(word ptr word word word)
W16EXPORT W16M_USER,       99,      8,  w16u_dlgdirsel      ; DlgDirSelect(word ptr word)
W16EXPORT W16M_KERNEL,     95,      4,  w16k_loadlib        ; LoadLibrary(str)
W16EXPORT W16M_KERNEL,     96,      2,  w16k_freelib        ; FreeLibrary(word)
W16EXPORT W16M_KERNEL,     46,      2,  w16k_freelib        ; FreeModule(word): FreeLibrary's (124.25.15)
W16EXPORT W16M_KERNEL,     37,      0,  w16k_curpdb         ; GetCurrentPDB()
W16EXPORT W16M_KERNEL,     93,      4,  w16k_codehandle     ; GetCodeHandle(segptr)
W16EXPORT W16M_KERNEL,     199,     2,  w16k_sethcount      ; SetHandleCount(word)
W16EXPORT W16M_USER,       61,      14, w16u_scrollwnd      ; ScrollWindow(word s_word s_word ptr ptr)
W16EXPORT W16M_USER,       62,      8,  w16u_setscrollpos   ; SetScrollPos(word word s_word word)
W16EXPORT W16M_USER,       63,      4,  w16u_getscrollpos   ; GetScrollPos(word word)
W16EXPORT W16M_USER,       64,      10, w16u_setscrollrng   ; SetScrollRange(word word s_word s_word word)
W16EXPORT W16M_USER,       65,      12, w16u_getscrollrng   ; GetScrollRange(word word ptr ptr)
W16EXPORT W16M_USER,       267,     6,  w16u_showsb         ; ShowScrollBar(word word word)
W16EXPORT W16M_GDI,        38,      14, w16g_escape         ; Escape(word word word segptr segptr)
W16EXPORT W16M_USER,       196,     20, w16u_tabtext        ; TabbedTextOut(word s_word s_word ptr s_word s_word ptr s_word)
W16EXPORT W16M_USER,       197,     14, w16u_tabext         ; GetTabbedTextExtent(word ptr word word ptr)
W16EXPORT W16M_USER,       163,     8,  w16u_crecaret       ; CreateCaret(word word word word)
W16EXPORT W16M_USER,       164,     0,  w16u_descaret       ; DestroyCaret()
W16EXPORT W16M_USER,       165,     4,  w16u_setcaretpos    ; SetCaretPos(s_word s_word)
W16EXPORT W16M_USER,       166,     2,  w16u_hidecaret      ; HideCaret(word)
W16EXPORT W16M_USER,       167,     2,  w16u_showcaret      ; ShowCaret(word)
W16EXPORT W16M_USER,       168,     2,  w16u_setblink       ; SetCaretBlinkTime(word)
W16EXPORT W16M_USER,       169,     0,  w16u_getblink       ; GetCaretBlinkTime()
W16EXPORT W16M_USER,       183,     4,  w16u_getcaretpos    ; GetCaretPos(ptr)
W16EXPORT W16M_USER,       190,     8,  w16u_getupdrect     ; GetUpdateRect(word ptr word)
W16EXPORT W16M_USER,       60,      0,  w16u_getactive      ; GetActiveWindow()
W16EXPORT W16M_USER,       52,      0,  w16u_anypopup       ; AnyPopup()
W16EXPORT W16M_USER,       105,     4,  w16_ans0            ; FlashWindow(word word)
W16EXPORT W16M_USER,       162,     8,  w16u_hilite         ; HiliteMenuItem(word word word word)
W16EXPORT W16M_USER,       51,      2,  w16_ans0            ; BEAR51 = IsTwoByteCharPrefix(word): no
W16EXPORT W16M_GDI,        153,     16, w16g_creic          ; CreateIC(str str str ptr)
W16EXPORT W16M_GDI,        22,      10, w16g_intclip        ; IntersectClipRect(word s_word x4)
W16EXPORT W16M_GDI,        30,      2,  w16g_savedc         ; SaveDC(word)
W16EXPORT W16M_GDI,        39,      4,  w16g_restdc         ; RestoreDC(word s_word)
W16EXPORT W16M_GDI,        74,      10, w16g_getbmbits      ; GetBitmapBits(word long ptr)
W16EXPORT W16M_KERNEL,     55,      4,  w16k_catch          ; Catch(ptr)
W16EXPORT W16M_KERNEL,     56,      6,  w16k_throw          ; Throw(ptr word)
W16EXPORT W16M_USER,       200,     8,  w16u_opencomm       ; OpenComm(str word word)
W16EXPORT W16M_USER,       201,     4,  w16_ansm1           ; SetCommState(ptr)
W16EXPORT W16M_USER,       202,     6,  w16_ansm1           ; GetCommState(s_word ptr)
W16EXPORT W16M_USER,       203,     6,  w16_ans0            ; GetCommError(s_word ptr)
W16EXPORT W16M_USER,       205,     8,  w16_ansm1           ; WriteComm(s_word ptr s_word)
W16EXPORT W16M_USER,       207,     2,  w16_ansm1           ; CloseComm(s_word)
W16EXPORT W16M_USER,       215,     4,  w16_ansm1           ; FlushComm(s_word word)
W16EXPORT W16M_KERNEL,     47,      4,  w16k_getmodh        ; GetModuleHandle(segstr)
W16EXPORT W16M_KERNEL,     157,     4,  w16_ans0            ; GetCurPID(long)
W16EXPORT W16M_KEYBOARD,   131,     4,  w16kb_mapvk         ; MapVirtualKey(word word)
W16EXPORT W16M_KERNEL,     158,     2,  w16_ans0            ; IsWinOldApTask(word)
W16EXPORT W16M_USER,       117,     2,  w16u_wndfromdc      ; WindowFromDC(word)
W16EXPORT W16M_USER,       170,     2,  w16_ans0            ; ArrangeIconicWindows(word)
W16EXPORT W16M_USER,       172,     4,  w16u_switchto       ; SwitchToThisWindow(word word)
W16EXPORT W16M_USER,       198,     4,  w16_ans0            ; CascadeChildWindows(word word)
W16EXPORT W16M_USER,       199,     4,  w16_ans0            ; TileChildWindows(word word)
W16EXPORT W16M_USER,       262,     4,  w16u_getwindow      ; GetWindow(word word)
W16EXPORT W16M_USER,       278,     0,  w16u_desktop        ; GetDesktopHwnd()
W16EXPORT W16M_GDI,        3,       4,  w16g_setmapmode     ; SetMapMode(word word)
W16EXPORT W16M_GDI,        12,      6,  w16g_setwext        ; SetWindowExt(word s_word s_word)
W16EXPORT W16M_GDI,        13,      6,  w16g_setvorg        ; SetViewportOrg(word s_word s_word)
W16EXPORT W16M_GDI,        14,      6,  w16g_setvext        ; SetViewportExt(word s_word s_word)
W16EXPORT W16M_GDI,        49,      4,  w16g_crebmpi        ; CreateBitmapIndirect(ptr)
W16EXPORT W16M_GDI,        104,     6,  w16g_rectvis        ; RectVisibleOld(word ptr)
W16EXPORT W16M_GDI,        123,     4,  w16_ans0            ; PlayMetaFile(word word)
W16EXPORT W16M_GDI,        159,     2,  w16_ans0            ; GetMetaFileBits(word)
W16EXPORT W16M_GDI,        160,     2,  w16_ans0            ; SetMetaFileBits(word)
W16EXPORT W16M_GDI,        360,     4,  w16g_crepal         ; CreatePalette(ptr)
W16EXPORT W16M_GDI,        363,     10, w16g_getpalent      ; GetPaletteEntries(word word word ptr)
W16EXPORT W16M_GDI,        366,     2,  w16_ans0            ; UpdateColors(word)
W16EXPORT W16M_USER,       145,     4,  w16i_addatom        ; RegisterClipboardFormat(str)
W16EXPORT W16M_USER,       146,     8,  w16i_atomname       ; GetClipboardFormatName(word ptr s_word)
W16EXPORT W16M_USER,       147,     2,  w16u_setcbview      ; SetClipboardViewer(word)
W16EXPORT W16M_USER,       149,     4,  w16u_cbchain        ; ChangeClipboardChain(word word)
W16EXPORT W16M_USER,       282,     6,  w16g_selpal         ; SelectPalette(word word word)
W16EXPORT W16M_USER,       283,     2,  w16_ans0            ; RealizePalette(word)
W16EXPORT W16M_GDI,        128,     6,  w16g_muldiv         ; MulDiv(s_word s_word s_word)
W16EXPORT W16M_GDI,        350,     10, w16g_charwidth      ; GetCharWidth(word word word ptr)
W16EXPORT W16M_GDI,        330,     14, w16g_enumfam        ; EnumFontFamilies(word str segptr long)
W16EXPORT W16M_KEYBOARD,   129,     2,  w16kb_vkscan        ; VkKeyScan(word)
W16EXPORT W16M_USER,       119,     0,  w16u_msgpos         ; GetMessagePos()
W16EXPORT W16M_USER,       30,      4,  w16u_wndfrompt      ; WindowFromPoint(long)
W16EXPORT W16M_USER,       466,     6,  w16u_drawfocus      ; DrawFocusRect(word ptr)
W16EXPORT W16M_USER,       67,      2,  w16u_getdc          ; GetWindowDC(word): the client's
W16EXPORT W16M_USER,       17,      4,  w16u_getcurpos      ; GetCursorPos(ptr)
W16EXPORT W16M_USER,       452,     34, w16u_createwnd      ; CreateWindowEx(long str str long s_word x4 word word word segptr)
W16EXPORT W16M_GDI,        36,      8,  w16g_polygon        ; Polygon(word ptr word)
W16EXPORT W16M_GDI,        11,      6,  w16g_setworg        ; SetWindowOrg(word s_word s_word)
W16EXPORT W16M_GDI,        92,      8,  w16g_textface       ; GetTextFace(word s_word ptr)
W16EXPORT W16M_GDI,        313,     6,  w16g_rastcaps       ; GetRasterizerCaps(ptr word)
W16EXPORT W16M_GDI,        367,     10, w16_ans0            ; AnimatePalette(word word word ptr)
W16EXPORT W16M_GDI,        370,     6,  w16g_nearpal        ; GetNearestPaletteIndex(word long)
W16EXPORT W16M_USER,       121,     6,  w16u_sethook        ; SetWindowsHook(s_word segptr)
W16EXPORT W16M_USER,       234,     6,  w16u_unhook         ; UnhookWindowsHook(s_word segptr)
W16EXPORT W16M_USER,       235,     12, w16u_defhook        ; DefHookProc(s_word word long ptr)
W16EXPORT W16M_USER,       291,     10, w16u_sethookex      ; SetWindowsHookEx(s_word segptr word word): kept and answered (124.25.22)
W16EXPORT W16M_USER,       292,     4,  w16_ans1            ; UnhookWindowsHookEx(long): TRUE
W16EXPORT W16M_USER,       293,     12, w16_ans0            ; CallNextHookEx(long s_word word long): 0
W16EXPORT W16M_USER,       236,     0,  w16u_getcapture     ; GetCapture()
W16EXPORT W16M_USER,       21,      0,  w16u_dblclktime     ; GetDoubleClickTime()
W16EXPORT W16M_USER,       222,     4,  w16u_getkbstate     ; GetKeyboardState(ptr)
W16EXPORT W16M_USER,       223,     4,  w16u_setkbstate     ; SetKeyboardState(ptr)
W16EXPORT W16M_USER,       58,      8,  w16u_getclsname     ; GetClassName(word ptr s_word)
W16EXPORT W16M_USER,       54,      8,  w16u_enumwnd        ; EnumWindows(segptr long)
W16EXPORT W16M_KERNEL,     111,     2,  w16k_glock          ; GlobalWire(word)
W16EXPORT W16M_KERNEL,     112,     2,  w16k_gunlock        ; GlobalUnWire(word)
W16EXPORT W16M_KERNEL,     154,     4,  w16k_gnotify        ; GlobalNotify(segptr)
W16EXPORT W16M_KERNEL,     163,     2,  w16k_glruold        ; GlobalLRUOldest(word)
W16EXPORT W16M_KERNEL,     164,     2,  w16k_glru           ; GlobalLRUNewest(word)
W16EXPORT W16M_KERNEL,     169,     2,  w16k_gspace         ; GetFreeSpace(word)
W16EXPORT W16M_KERNEL,     92,      2,  w16k_tempdrv        ; GetTempDrive(byte)
W16EXPORT W16M_USER,       16,      4,  w16_ans0            ; ClipCursor(ptr)
W16EXPORT W16M_USER,       73,      4,  w16u_rectempty      ; SetRectEmpty(ptr)
W16EXPORT W16M_USER,       75,      4,  w16u_isrempty       ; IsRectEmpty(ptr)
W16EXPORT W16M_USER,       80,      12, w16u_unionrect      ; UnionRect(ptr ptr ptr)
W16EXPORT W16M_USER,       402,     6,  w16u_cbprio         ; GetPriorityClipboardFormat(ptr s_word)
W16EXPORT W16M_GDI,        75,      2,  w16g_getbkcol       ; GetBkColor(word)
W16EXPORT W16M_GDI,        85,      2,  w16g_getrop2        ; GetROP2(word)
W16EXPORT W16M_GDI,        97,      2,  w16g_getworg        ; GetWindowOrg(word)
W16EXPORT W16M_GDI,        149,     2,  w16_ans0            ; GetBrushOrg(word)
W16EXPORT W16M_GDI,        6,       4,  w16g_setpfmode      ; SetPolyFillMode(word word)
W16EXPORT W16M_GDI,        7,       4,  w16g_setsbmode      ; SetStretchBltMode(word word)
W16EXPORT W16M_GDI,        99,      8,  w16g_lptodp         ; LPtoDP(word ptr s_word)
W16EXPORT W16M_GDI,        67,      8,  w16g_dptolp         ; DPtoLP(word ptr s_word)
W16EXPORT W16M_GDI,        37,      8,  w16g_polyline       ; Polyline(word ptr word)
W16EXPORT W16M_GDI,        163,     6,  w16_ans0            ; SetBitmapDimension(word s_word s_word)
W16EXPORT W16M_GDI,        156,     6,  w16g_cmpbmp         ; CreateDiscardableBitmap(word word word)
W16EXPORT W16M_GDI,        70,      14, w16g_enumfam        ; EnumFonts(word str segptr long)
W16EXPORT W16M_GDI,        71,      12, w16g_enumobj        ; EnumObjects(word word segptr long)
W16EXPORT W16M_COMMDLG,    1,       4,  w16c_getopen        ; GetOpenFileName(segptr)
W16EXPORT W16M_COMMDLG,    2,       4,  w16c_getsave        ; GetSaveFileName(segptr)
W16EXPORT W16M_COMMDLG,    20,      4,  w16c_printdlg       ; PrintDlg(segptr)
W16EXPORT W16M_COMMDLG,    11,      4,  w16c_findtext       ; FindText(segptr)
W16EXPORT W16M_COMMDLG,    12,      4,  w16c_findtext       ; ReplaceText(segptr)
W16EXPORT W16M_COMMDLG,    26,      0,  w16c_exterr         ; CommDlgExtendedError()
W16EXPORT W16M_COMMDLG,    27,      10, w16c_filetitle      ; GetFileTitle(str ptr word)
W16EXPORT W16M_SHELL,      9,       4,  w16_ans0            ; DragAcceptFiles(word word)
W16EXPORT W16M_SHELL,      12,      2,  w16_ans0            ; DragFinish(word)
W16EXPORT W16M_SHELL,      11,      10, w16_ans0            ; DragQueryFile(word s_word ptr s_word)
W16EXPORT W16M_SHELL,      13,      6,  w16_ans0            ; DragQueryPoint(word ptr)
W16EXPORT W16M_COMMDLG,    15,      4,  w16c_choosefont     ; ChooseFont(segptr)
W16EXPORT W16M_COMMDLG,    5,       4,  w16c_choosecol      ; ChooseColor(ptr)
W16EXPORT W16M_SHELL,      1,       12, w16r_open           ; RegOpenKey(long str ptr)
W16EXPORT W16M_SHELL,      2,       12, w16r_create         ; RegCreateKey(long str ptr)
W16EXPORT W16M_SHELL,      3,       4,  w16r_close          ; RegCloseKey(long)
W16EXPORT W16M_SHELL,      4,       8,  w16r_delete         ; RegDeleteKey(long str)
W16EXPORT W16M_SHELL,      5,       20, w16r_setval         ; RegSetValue(long str long str long)
W16EXPORT W16M_SHELL,      6,       16, w16r_queryval       ; RegQueryValue(long str ptr ptr)
W16EXPORT W16M_SHELL,      7,       16, w16r_enum           ; RegEnumKey(long long ptr long)
W16EXPORT W16M_SHELL,      20,      20, w16c_shexec         ; ShellExecute(word str str str str s_word)
W16EXPORT W16M_SHELL,      21,      12, w16c_findexe        ; FindExecutable(str str ptr)
; OLECLI and OLESVR (SPEC.md 124.24.7): every function in their .spec tables,
; each one of eight answers - generated from tools/win16spec/ by ordinal
W16EXPORT W16M_OLECLI,     2,       4,  w16o_obj            ; OleDelete(segptr)
W16EXPORT W16M_OLECLI,     3,       8,  w16o_obj            ; OleSaveToStream(segptr segptr)
W16EXPORT W16M_OLECLI,     4,       24, w16o_class          ; OleLoadFromStream(segptr str segptr long str ptr)
W16EXPORT W16M_OLECLI,     6,       20, w16o_class          ; OleClone(segptr segptr long str ptr)
W16EXPORT W16M_OLECLI,     8,       8,  w16o_obj            ; OleEqual(segptr segptr)
W16EXPORT W16M_OLECLI,     9,       8,  w16o_fmt            ; OleQueryLinkFromClip(str word word)
W16EXPORT W16M_OLECLI,     10,      8,  w16o_fmt            ; OleQueryCreateFromClip(str word word)
W16EXPORT W16M_OLECLI,     11,      24, w16o_class          ; OleCreateLinkFromClip(str segptr long str ptr word word)
W16EXPORT W16M_OLECLI,     12,      24, w16o_class          ; OleCreateFromClip(str segptr long str long word word)
W16EXPORT W16M_OLECLI,     13,      4,  w16o_obj            ; OleCopyToClipboard(segptr)
W16EXPORT W16M_OLECLI,     14,      8,  w16o_obj            ; OleQueryType(segptr ptr)
W16EXPORT W16M_OLECLI,     15,      12, w16o_obj            ; OleSetHostNames(long str str)
W16EXPORT W16M_OLECLI,     16,      6,  w16o_obj            ; OleSetTargetDevice(segptr word)
W16EXPORT W16M_OLECLI,     17,      8,  w16o_obj            ; OleSetBounds(segptr ptr)
W16EXPORT W16M_OLECLI,     18,      8,  w16o_obj            ; OleQueryBounds(long ptr)
W16EXPORT W16M_OLECLI,     19,      16, w16o_obj            ; OleDraw(long word ptr ptr word)
W16EXPORT W16M_OLECLI,     20,      4,  w16o_obj            ; OleQueryOpen(segptr)
W16EXPORT W16M_OLECLI,     21,      16, w16o_obj            ; OleActivate(segptr word word word word ptr)
W16EXPORT W16M_OLECLI,     22,      4,  w16o_obj            ; OleUpdate(segptr)
W16EXPORT W16M_OLECLI,     23,      4,  w16o_obj            ; OleReconnect(segptr)
W16EXPORT W16M_OLECLI,     24,      8,  w16o_obj            ; OleGetLinkUpdateOptions(segptr ptr)
W16EXPORT W16M_OLECLI,     25,      6,  w16o_obj            ; OleSetLinkUpdateOptions(segptr word)
W16EXPORT W16M_OLECLI,     26,      6,  w16o_ok             ; OleEnumFormats(segptr word)
W16EXPORT W16M_OLECLI,     27,      4,  w16o_obj            ; OleClose(segptr)
W16EXPORT W16M_OLECLI,     28,      10, w16o_obj            ; OleGetData(segptr word ptr)
W16EXPORT W16M_OLECLI,     29,      8,  w16o_obj            ; OleSetData(segptr word word)
W16EXPORT W16M_OLECLI,     34,      28, w16o_class          ; OleCreate(str segptr str long str ptr word word)
W16EXPORT W16M_OLECLI,     35,      4,  w16o_ok             ; OleQueryReleaseStatus(segptr)
W16EXPORT W16M_OLECLI,     36,      4,  w16o_ok             ; OleQueryReleaseError(long)
W16EXPORT W16M_OLECLI,     37,      4,  w16o_ok             ; OleQueryReleaseMethod(long)
W16EXPORT W16M_OLECLI,     38,      32, w16o_class          ; OleCreateFromFile(str segptr str str long str ptr word word)
W16EXPORT W16M_OLECLI,     40,      4,  w16o_obj            ; OleRelease(segptr)
W16EXPORT W16M_OLECLI,     41,      16, w16o_hnd0           ; OleRegisterClientDoc(ptr ptr long ptr)
W16EXPORT W16M_OLECLI,     42,      4,  w16o_ok             ; OleRevokeClientDoc(long)
W16EXPORT W16M_OLECLI,     43,      8,  w16o_ok             ; OleRenameClientDoc(long ptr)
W16EXPORT W16M_OLECLI,     44,      4,  w16o_ok             ; OleRevertClientDoc(long)
W16EXPORT W16M_OLECLI,     45,      4,  w16o_ok             ; OleSavedClientDoc(long)
W16EXPORT W16M_OLECLI,     46,      8,  w16o_obj            ; OleRename(segptr str)
W16EXPORT W16M_OLECLI,     47,      8,  w16o_nul0           ; OleEnumObjects(long ptr)
W16EXPORT W16M_OLECLI,     48,      12, w16o_obj            ; OleQueryName(segptr str ptr)
W16EXPORT W16M_OLECLI,     49,      8,  w16o_obj            ; OleSetColorScheme(segptr ptr)
W16EXPORT W16M_OLECLI,     54,      8,  w16o_obj            ; OleLockServer(segptr ptr)
W16EXPORT W16M_OLECLI,     55,      4,  w16o_obj            ; OleUnlockServer(segptr)
W16EXPORT W16M_OLECLI,     56,      8,  w16o_obj            ; OleQuerySize(long ptr)
W16EXPORT W16M_OLECLI,     58,      30, w16o_class          ; OleCreateInvisible(str segptr str long str ptr word word word)
W16EXPORT W16M_OLECLI,     59,      0,  w16o_ok             ; OleQueryClientVersion()
W16EXPORT W16M_OLECLI,     60,      2,  w16o_ok             ; OleIsDcMeta(word)
; ...and the eight winevdm's table names as stubs, sized from the Windows 3.1
; SDK's ole.h (Cardfile and Write import OleObjectConvert and
; OleCreateLinkFromFile)
W16EXPORT W16M_OLECLI,     7,       24, w16o_class          ; OleCopyFromLink(segptr str segptr long str ptr)
W16EXPORT W16M_OLECLI,     30,      8,  w16o_obj            ; OleQueryProtocol(segptr str)
W16EXPORT W16M_OLECLI,     31,      4,  w16o_obj            ; OleQueryOutOfDate(segptr)
W16EXPORT W16M_OLECLI,     32,      24, w16o_obj            ; OleObjectConvert(segptr str segptr long str ptr)
W16EXPORT W16M_OLECLI,     33,      28, w16o_class          ; OleCreateFromTemplate(str segptr str long str ptr word word)
W16EXPORT W16M_OLECLI,     39,      36, w16o_class          ; OleCreateLinkFromFile(str segptr str str str long str ptr word word)
W16EXPORT W16M_OLECLI,     50,      6,  w16o_obj            ; OleRequestData(segptr word)
W16EXPORT W16M_OLECLI,     57,      8,  w16o_obj            ; OleExecute(segptr word word)
W16EXPORT W16M_OLESVR,     2,       16, w16o_hnd4           ; OleRegisterServer(str segptr ptr word word)
W16EXPORT W16M_OLESVR,     3,       4,  w16o_ok             ; OleRevokeServer(long)
W16EXPORT W16M_OLESVR,     4,       4,  w16o_ok             ; OleBlockServer(long)
W16EXPORT W16M_OLESVR,     5,       8,  w16o_bool0          ; OleUnblockServer(long ptr)
W16EXPORT W16M_OLESVR,     6,       16, w16o_hnd0           ; OleRegisterServerDoc(long str segptr ptr)
W16EXPORT W16M_OLESVR,     7,       4,  w16o_ok             ; OleRevokeServerDoc(long)
W16EXPORT W16M_OLESVR,     8,       8,  w16o_ok             ; OleRenameServerDoc(long str)
W16EXPORT W16M_OLESVR,     9,       4,  w16o_ok             ; OleRevertServerDoc(long)
W16EXPORT W16M_OLESVR,     10,      4,  w16o_ok             ; OleSavedServerDoc(long)
W16EXPORT W16M_OLESVR,     11,      4,  w16o_ok             ; OleRevokeObject(ptr)
W16EXPORT W16M_OLESVR,     12,      0,  w16o_ok             ; OleQueryServerVersion()
; DDEML (SPEC.md 124.25.26): Windows 3.1 with no DDE server running
W16EXPORT W16M_DDEML,      2,       16, w16dd_init         ; DdeInitialize(ptr segptr long long)
W16EXPORT W16M_DDEML,      3,       4,  w16_ans1           ; DdeUninitialize(long)
W16EXPORT W16M_DDEML,      4,       20, w16o_ok            ; DdeConnectList(long long long long ptr)
W16EXPORT W16M_DDEML,      5,       8,  w16o_ok            ; DdeQueryNextServer(long long)
W16EXPORT W16M_DDEML,      6,       4,  w16o_ok            ; DdeDisconnectList(long)
W16EXPORT W16M_DDEML,      7,       16, w16o_ok            ; DdeConnect(long long long ptr)
W16EXPORT W16M_DDEML,      8,       4,  w16o_ok            ; DdeDisconnect(long)
W16EXPORT W16M_DDEML,      9,       12, w16o_ok            ; DdeQueryConvInfo(long long ptr)
W16EXPORT W16M_DDEML,      10,      12, w16o_ok            ; DdeSetUserHandle(long long long)
W16EXPORT W16M_DDEML,      11,      28, w16o_ok            ; DdeClientTransaction(ptr long long long word word long ptr)
W16EXPORT W16M_DDEML,      12,      12, w16o_ok            ; DdeAbandonTransaction(long long long)
W16EXPORT W16M_DDEML,      13,      12, w16o_ok            ; DdePostAdvise(long long long)
W16EXPORT W16M_DDEML,      14,      24, w16o_ok            ; DdeCreateDataHandle(long ptr long long long word word)
W16EXPORT W16M_DDEML,      15,      16, w16o_ok            ; DdeAddData(long ptr long long)
W16EXPORT W16M_DDEML,      16,      16, w16o_ok            ; DdeGetData(long ptr long long)
W16EXPORT W16M_DDEML,      17,      8,  w16o_ok            ; DdeAccessData(long ptr)
W16EXPORT W16M_DDEML,      18,      4,  w16o_ok            ; DdeUnaccessData(long)
W16EXPORT W16M_DDEML,      19,      4,  w16o_ok            ; DdeFreeDataHandle(long)
W16EXPORT W16M_DDEML,      20,      4,  w16dd_err          ; DdeGetLastError(long)
W16EXPORT W16M_DDEML,      21,      10, w16dd_crhsz        ; DdeCreateStringHandle(long str word)
W16EXPORT W16M_DDEML,      22,      8,  w16_ans1           ; DdeFreeStringHandle(long long)
W16EXPORT W16M_DDEML,      23,      18, w16dd_qstr         ; DdeQueryString(long long ptr long word)
W16EXPORT W16M_DDEML,      24,      8,  w16_ans1           ; DdeKeepStringHandle(long long)
W16EXPORT W16M_DDEML,      26,      10, w16o_ok            ; DdeEnableCallback(long long word)
W16EXPORT W16M_DDEML,      27,      14, w16_ans1           ; DdeNameService(long long long word)
W16EXPORT W16M_DDEML,      36,      8,  w16dd_cmp          ; DdeCmpStringHandles(long long)
W16EXPORT W16M_DDEML,      37,      4,  w16o_ok            ; DdeReconnect(long)
; LZEXPAND (SPEC.md 124.24.8) and VER (124.24.9), in part 9 (w16lzver.inc)
W16EXPORT W16M_LZEXPAND,   1,       4,  w16z_lzcopy         ; LZCopy(word word)
W16EXPORT W16M_LZEXPAND,   2,       10, w16z_lzopen         ; LZOpenFile(str ptr word)
W16EXPORT W16M_LZEXPAND,   3,       2,  w16z_lzinit         ; LZInit(word)
W16EXPORT W16M_LZEXPAND,   4,       8,  w16z_lzseek         ; LZSeek(word long word)
W16EXPORT W16M_LZEXPAND,   5,       8,  w16z_lzread         ; LZRead(word ptr word)
W16EXPORT W16M_LZEXPAND,   6,       2,  w16z_lzclose        ; LZClose(word)
W16EXPORT W16M_LZEXPAND,   7,       0,  w16_ans1            ; LZStart()
W16EXPORT W16M_LZEXPAND,   8,       4,  w16z_lzcopy         ; CopyLZFile(word word)
W16EXPORT W16M_LZEXPAND,   9,       0,  w16_ans0            ; LZDone()
W16EXPORT W16M_LZEXPAND,   10,      8,  w16z_expname        ; GetExpandedName(str ptr)
W16EXPORT W16M_VER,        2,       16, w16v_ressize        ; GetFileResourceSize(str str str ptr)
W16EXPORT W16M_VER,        3,       24, w16v_res            ; GetFileResource(str str str long long ptr)
W16EXPORT W16M_VER,        6,       8,  w16v_vsize          ; GetFileVersionInfoSize(str ptr)
W16EXPORT W16M_VER,        7,       16, w16v_vinfo          ; GetFileVersionInfo(str long long ptr)
W16EXPORT W16M_VER,        8,       30, w16v_findfile       ; VerFindFile(word str str str ptr ptr ptr ptr)
W16EXPORT W16M_VER,        9,       30, w16v_install        ; VerInstallFile(word str str str str str ptr ptr)
W16EXPORT W16M_VER,        10,      8,  w16v_lang           ; VerLanguageName(word ptr word)
W16EXPORT W16M_VER,        11,      16, w16v_query          ; VerQueryValue(segptr str ptr ptr)
W16EXPORT W16M_GDI,        106,     10, w16g_setbmbits      ; SetBitmapBits(word long ptr)
W16EXPORT W16M_GDI,        440,     18, w16g_setdibits      ; SetDIBits(word word word word ptr ptr word)
W16EXPORT W16M_GDI,        441,     18, w16g_getdibits      ; GetDIBits(word word word word ptr ptr word)
W16EXPORT W16M_GDI,        25,      10, w16g_flood          ; FloodFill(word s_word s_word long)
W16EXPORT W16M_GDI,        372,     12, w16g_xflood         ; ExtFloodFill(word s_word s_word long word)
W16EXPORT W16M_GDI,        64,      8,  w16g_rectrgn        ; CreateRectRgn(s_word s_word s_word s_word)
W16EXPORT W16M_GDI,        63,      8,  w16g_polyrgn        ; CreatePolygonRgn(ptr word word)
W16EXPORT W16M_GDI,        44,      4,  w16g_selclip        ; SelectClipRgn(word word)
W16EXPORT W16M_GDI,        21,      10, w16g_exclclip       ; ExcludeClipRect(word s_word s_word s_word s_word)
W16EXPORT W16M_GDI,        58,      6,  w16g_solidbrush     ; CreateHatchBrush(word long)
; what Visual Basic 3.0's runtime imports (SPEC.md 124.25.14, w16rgn.inc)
W16EXPORT W16M_GDI,        15,      6,  w16g_offworg        ; OffsetWindowOrg(word s_word s_word)
W16EXPORT W16M_GDI,        23,      18, w16g_arc            ; Arc(word s_word x8)
W16EXPORT W16M_GDI,        26,      18, w16g_pie            ; Pie(word s_word x8)
W16EXPORT W16M_GDI,        50,      4,  w16g_brind          ; CreateBrushIndirect(ptr)
W16EXPORT W16M_GDI,        62,      4,  w16g_penind         ; CreatePenIndirect(ptr)
W16EXPORT W16M_GDI,        151,     6,  w16_ans0            ; CopyMetaFile(word str)
W16EXPORT W16M_GDI,        172,     10, w16g_setrectrgn     ; SetRectRgn(word s_word x4)
W16EXPORT W16M_GDI,        175,     12, w16_ans0            ; EnumMetaFile(word word segptr long)
W16EXPORT W16M_GDI,        176,     12, w16_ans0            ; PlayMetaFileRecord(word ptr ptr word)
; the text calls that draw or measure in the face of the DC's font (SPEC.md
; 124.24.4): their rows carry W16B_DCF
%define w16dcf_w16g_textout
%define w16dcf_w16g_exttext
%define w16dcf_w16g_textext
%define w16dcf_w16g_textmet
%define w16dcf_w16g_textface
%define w16dcf_w16g_charwidth
%define w16dcf_w16u_drawtext
%define w16dcf_w16u_tabtext
%define w16dcf_w16u_tabext
; the calls that draw on, or read or set the state of, the DC they are given:
; their rows carry W16B_MDC, and one given a memory DC runs in that DC's state
; and draws into its bitmap (SPEC.md 124.25.3). SelectObject, BitBlt, PatBlt
; and StretchBlt find the memory DC themselves; SaveDC and RestoreDC answer
; one as they answer any DC but the window's
; A resource call: its first argument (the highest) is an hInstance, or the
; resource's own handle, and a library's makes the call read the library's
; resources (w16_rin, SPEC.md 124.23.6)
%define w16res_w16k_findres
%define w16res_w16k_loadres
%define w16res_w16k_freeres
%define w16res_w16k_sizeres
%define w16res_w16u_loadbmp
%define w16res_w16u_loadcursor
%define w16res_w16u_loadicon
%define w16res_w16u_loadstr
%define w16res_w16u_loadmenu
%define w16res_w16u_loadaccel
%define w16res_w16u_destroyicon
%define w16res_w16u_dlgbox
%define w16res_w16u_credlg
%define w16res_w16u_dlgboxp
%define w16res_w16u_credlgp
%define w16mdc_w16g_setrop2
%define w16mdc_w16g_getrop2
%define w16mdc_w16g_settextcol
%define w16mdc_w16g_setbkcol
%define w16mdc_w16g_getbkcol
%define w16mdc_w16g_setbkmode
%define w16mdc_w16g_settalign
%define w16mdc_w16g_moveto
%define w16mdc_w16g_lineto
%define w16mdc_w16g_rect
%define w16mdc_w16g_roundrect
%define w16mdc_w16g_ellipse
%define w16mdc_w16g_arc
%define w16mdc_w16g_pie
%define w16mdc_w16g_offworg
%define w16mdc_w16g_polygon
%define w16mdc_w16g_polyline
%define w16mdc_w16g_setpixel
%define w16mdc_w16g_textout
%define w16mdc_w16g_exttext
%define w16mdc_w16g_textext
%define w16mdc_w16g_textmet
%define w16mdc_w16g_textface
%define w16mdc_w16g_charwidth
%define w16mdc_w16g_setdib
%define w16mdc_w16g_setbrorg
%define w16mdc_w16g_ptvisible
%define w16mdc_w16g_setworg
%define w16mdc_w16g_getworg
%define w16mdc_w16g_setvorg
%define w16mdc_w16g_setmapmode
%define w16mdc_w16g_setwext
%define w16mdc_w16g_setvext
%define w16mdc_w16g_lptodp
%define w16mdc_w16g_dptolp
%define w16mdc_w16g_setpfmode
%define w16mdc_w16g_setsbmode
%define w16mdc_w16g_intclip
%define w16mdc_w16g_rectvis
%define w16mdc_w16g_getdcorg
%define w16mdc_w16g_xflood
%define w16mdc_w16g_flood
%define w16mdc_w16g_selclip
%define w16mdc_w16g_exclclip
%define w16mdc_w16u_drawtext
%define w16mdc_w16u_tabtext
%define w16mdc_w16u_tabext
%define w16mdc_w16u_fillrect
%define w16mdc_w16u_framerect
%define w16mdc_w16u_invrect
%define w16mdc_w16u_drawfocus
%define w16mdc_w16g_gettextcol
%define w16mdc_w16g_gettalign
%define w16mdc_w16g_getcurpos
%define w16mdc_w16g_clipbox
%define w16mdc_w16g_fillrgn
%define w16mdc_w16u_graystr
; Windows 3.1's Paintbrush (SPEC.md 124.25.10): atoms in the clipboard
; format table, and the answers a raster display and no metafile give
W16EXPORT W16M_KERNEL,     70,      4,  w16i_addatom        ; AddAtom(str)
W16EXPORT W16M_KERNEL,     69,      4,  w16i_findatom       ; FindAtom(str): the one atom table (124.34.3)
W16EXPORT W16M_KERNEL,     71,      2,  w16_ans0            ; DeleteAtom(word)
W16EXPORT W16M_USER,       268,     4,  w16i_addatom        ; GlobalAddAtom(str)
W16EXPORT W16M_USER,       269,     2,  w16_ans0            ; GlobalDeleteAtom(word)
W16EXPORT W16M_USER,       288,     0,  w16_ans0            ; GetMessageExtraInfo()
W16EXPORT W16M_GDI,        125,     4,  w16_ans0            ; CreateMetaFile(str)
W16EXPORT W16M_GDI,        126,     2,  w16_ans0            ; CloseMetaFile(word)
W16EXPORT W16M_GDI,        307,     10, w16_ans0            ; GetCharABCWidths(word word word ptr)
W16EXPORT W16M_GDI,        439,     32, w16_ans0            ; StretchDIBits(word s_word*8 ptr ptr word long)
; Write 3.0 (SPEC.md 124.26.7): justification is not applied, no bitmap has a
; dimension set, and no message is ever sent from another task
W16EXPORT W16M_GDI,        10,      6,  w16_ans1            ; SetTextJustification(word s_word s_word)
W16EXPORT W16M_GDI,        162,     2,  w16_ans0            ; GetBitmapDimension(word)
W16EXPORT W16M_USER,       120,     0,  w16u_msgtime        ; GetMessageTime()
W16EXPORT W16M_USER,       192,     0,  w16_ans0            ; InSendMessage()
W16EXPORT W16M_USER,       55,      10, w16u_enumchild      ; EnumChildWindows(word segptr long)
; Windows Help, Terminal and Control Panel (SPEC.md 124.26.8): no window is
; ever zoomed or iconic, no port is ever open, and what the Control Panel
; sets for the desktop and the mouse is os8088's own Control Panel's
W16EXPORT W16M_GDI,        345,     2,  w16g_gettalign      ; GetTextAlign(word)
W16EXPORT W16M_GDI,        77,      6,  w16g_clipbox        ; GetClipBox(word ptr)
W16EXPORT W16M_GDI,        78,      2,  w16g_getcurpos      ; GetCurrentPosition(word)
W16EXPORT W16M_GDI,        90,      2,  w16g_gettextcol     ; GetTextColor(word)
W16EXPORT W16M_KERNEL,     36,      0,  w16k_curtask        ; GetCurrentTask()
W16EXPORT W16M_USER,       225,     10, w16u_enumwnd        ; EnumTaskWindows(word segptr long)
W16EXPORT W16M_USER,       272,     2,  w16u_iszoomed       ; IsZoomed(word)
W16EXPORT W16M_USER,       44,      2,  w16_ans1            ; OpenIcon(word)
W16EXPORT W16M_USER,       43,      2,  w16_ans0            ; CloseWindow(word): no icon to go to (124.25.13)
W16EXPORT W16M_USER,       238,     4,  w16_ans2            ; ExcludeUpdateRgn(word word): SIMPLEREGION, nothing excluded
W16EXPORT W16M_USER,       112,     0,  w16u_waitmsg        ; WaitMessage()
W16EXPORT W16M_USER,       24,      6,  w16i_remprop        ; RemoveProp(word ptr)
W16EXPORT W16M_USER,       25,      6,  w16i_getprop        ; GetProp(word str)
W16EXPORT W16M_USER,       26,      8,  w16i_setprop        ; SetProp(word str word)
W16EXPORT W16M_USER,       27,      6,  w16i_enumprops      ; EnumProps(word segptr)
W16EXPORT W16M_GDI,        65,      4,  w16g_rectrgni       ; CreateRectRgnIndirect(ptr)
W16EXPORT W16M_KERNEL,     106,     2,  w16k_swaparea       ; SetSwapAreaSize(word)
W16EXPORT W16M_KERNEL,     64,      4,  w16k_accres         ; AccessResource(word word)
W16EXPORT W16M_USER,       185,     22, w16u_graystr        ; GrayString(word word segptr long s_word s_word s_word s_word s_word)
W16EXPORT W16M_USER,       204,     8,  w16_ansm1           ; ReadComm(s_word ptr s_word)
W16EXPORT W16M_USER,       208,     4,  w16_ans0            ; SetCommEventMask(s_word word)
W16EXPORT W16M_USER,       210,     2,  w16_ansm1           ; SetCommBreak(s_word)
W16EXPORT W16M_USER,       211,     2,  w16_ansm1           ; ClearCommBreak(s_word)
W16EXPORT W16M_USER,       214,     4,  w16_ansm1           ; EscapeCommFunction(s_word s_word)
W16EXPORT W16M_USER,       229,     2,  w16u_topwnd         ; GetTopWindow(word)
W16EXPORT W16M_USER,       189,     0,  w16_ans0            ; GetSysModalWindow(): there is none (124.34.3)
W16EXPORT W16M_USER,       233,     4,  w16wp_setparent     ; SetParent(word word)
W16EXPORT W16M_USER,       403,     6,  w16wp_unregcls      ; UnregisterClass(str word)
W16EXPORT W16M_USER,       417,     0,  w16wp_chkdim        ; GetMenuCheckMarkDimensions(): a DWORD
W16EXPORT W16M_USER,       418,     10, w16_ans1            ; SetMenuItemBitmaps(word word word word word): TRUE
W16EXPORT W16M_USER,       436,     2,  w16wp_islower       ; IsCharLower(word)
W16EXPORT W16M_USER,       230,     4,  w16u_getwindow      ; GetNextWindow(word word)
W16EXPORT W16M_GDI,        161,     6,  w16g_ptinrgn        ; PtInRegion(word s_word s_word)
W16EXPORT W16M_GDI,        245,     6,  w16_ans0            ; GetSpoolJob(word long)
W16EXPORT W16M_GDI,        240,     10, w16_ansm1           ; OpenJob(str str word): SP_ERROR (124.34.3)
W16EXPORT W16M_GDI,        241,     8,  w16_ansm1           ; WriteSpool(word ptr word): SP_ERROR
W16EXPORT W16M_GDI,        242,     8,  w16_ans2            ; WriteDialog(word str word): IDCANCEL
W16EXPORT W16M_GDI,        243,     2,  w16_ansm1           ; CloseJob(word): SP_ERROR
W16EXPORT W16M_GDI,        244,     4,  w16_ansm1           ; DeleteJob(word word): SP_ERROR
W16EXPORT W16M_GDI,        246,     2,  w16_ansm1           ; StartSpoolPage(word): SP_ERROR
W16EXPORT W16M_GDI,        247,     2,  w16_ansm1           ; EndSpoolPage(word): SP_ERROR
W16EXPORT W16M_GDI,        40,      6,  w16g_fillrgn        ; FillRgn(word word word)
W16EXPORT W16M_GDI,        47,      8,  w16g_combrgn        ; CombineRgn(word word word s_word)
; WordPerfect 5.2 for Windows' GDI (SPEC.md 124.34.2)
W16EXPORT W16M_GDI,        41,      10, w16g_framergn       ; FrameRgn(word word word word word)
W16EXPORT W16M_GDI,        42,      4,  w16g_invrgn         ; InvertRgn(word word)
W16EXPORT W16M_GDI,        76,      2,  w16g_getbkmode      ; GetBkMode(word)
W16EXPORT W16M_GDI,        81,      2,  w16g_getmapmode     ; GetMapMode(word)
W16EXPORT W16M_GDI,        84,      2,  w16g_getpfmode      ; GetPolyFillMode(word)
W16EXPORT W16M_GDI,        101,     6,  w16g_offrgn         ; OffsetRgn(word s_word s_word)
W16EXPORT W16M_GDI,        134,     6,  w16g_rgnbox         ; GetRgnBox(word ptr)
W16EXPORT W16M_GDI,        173,     2,  w16g_getcliprgn     ; GetClipRgn(word)
W16EXPORT W16M_GDI,        349,     6,  w16_ans0            ; SetMapperFlags(word long): the old flags, 0
W16EXPORT W16M_GDI,        364,     10, w16g_setpalent      ; SetPaletteEntries(word word word ptr)
W16EXPORT W16M_GDI,        376,     6,  w16g_resetdc        ; ResetDC(word ptr)
W16EXPORT W16M_GDI,        444,     12, w16g_rrectrgn       ; CreateRoundRectRgn(s_word x6)
W16EXPORT W16M_GDI,        445,     4,  w16g_credibbr       ; CreateDIBPatternBrush(word word)
W16EXPORT W16M_GDI,        450,     12, w16g_polypoly       ; PolyPolygon(word ptr ptr word)
W16EXPORT W16M_GDI,        451,     12, w16g_ppolyrgn       ; CreatePolyPolygonRgn(ptr ptr word word)
W16EXPORT W16M_USER,       181,     10, w16_ans0            ; SetSysColors(s_word ptr ptr)
W16EXPORT W16M_USER,       186,     2,  w16_ans0            ; SwapMouseButton(word)
W16EXPORT W16M_USER,       191,     6,  w16u_chwndpt        ; ChildWindowFromPoint(word long)
W16EXPORT W16M_USER,       20,      2,  w16_ans0            ; SetDoubleClickTime(word)
W16EXPORT W16M_USER,       273,     8,  w16u_cpinfo         ; ControlPanelInfo(word word ptr)
W16EXPORT W16M_USER,       483,     10, w16u_spi            ; SystemParametersInfo(word word ptr word)
W16EXPORT W16M_USER,       279,     0,  w16_ans0            ; OldSetDeskPattern()
W16EXPORT W16M_USER,       284,     2,  w16u_freesysres     ; GetFreeSystemResources(word)
W16EXPORT W16M_USER,       285,     4,  w16_ans1            ; SetDeskWallPaper(str)
%ifdef PKG_MEGA                     ; the selector functions (124.31.6, w16sel.inc)
W16EXPORT W16M_KERNEL,     170,     2,  w16q_csds           ; AllocCStoDSAlias(word)
W16EXPORT W16M_KERNEL,     171,     2,  w16q_dscs           ; AllocDStoCSAlias(word)
W16EXPORT W16M_KERNEL,     175,     2,  w16q_alloc          ; AllocSelector(word)
W16EXPORT W16M_KERNEL,     176,     2,  w16q_free           ; FreeSelector(word)
W16EXPORT W16M_KERNEL,     177,     4,  w16q_presto         ; PrestoChangoSelector(word word)
W16EXPORT W16M_KERNEL,     184,     4,  w16q_dosalloc       ; GlobalDOSAlloc(long)
W16EXPORT W16M_KERNEL,     185,     2,  w16q_dosfree        ; GlobalDOSFree(word)
W16EXPORT W16M_KERNEL,     186,     2,  w16q_getbase        ; GetSelectorBase(word)
W16EXPORT W16M_KERNEL,     187,     6,  w16q_setbase        ; SetSelectorBase(word long)
W16EXPORT W16M_KERNEL,     188,     2,  w16q_getlim         ; GetSelectorLimit(word)
W16EXPORT W16M_KERNEL,     189,     6,  w16q_setlim         ; SetSelectorLimit(word long)
W16EXPORT W16M_KERNEL,     197,     2,  w16k_lockseg        ; GlobalFix(word)
W16EXPORT W16M_KERNEL,     198,     2,  w16k_lockseg        ; GlobalUnfix(word)
; MMSYSTEM (124.32), the arm's alone: the clock, the devices and mmio
W16EXPORT W16M_MMSYSTEM,   5,       0,  w16mm_ver            ; mmsystemGetVersion()
W16EXPORT W16M_MMSYSTEM,   601,     6,  w16mm_systime        ; timeGetSystemTime(ptr word)
W16EXPORT W16M_MMSYSTEM,   602,     14, w16mm_tset           ; timeSetEvent(word word segptr long word)
W16EXPORT W16M_MMSYSTEM,   603,     2,  w16mm_tkill          ; timeKillEvent(word)
W16EXPORT W16M_MMSYSTEM,   604,     6,  w16mm_tcaps          ; timeGetDevCaps(ptr word)
W16EXPORT W16M_MMSYSTEM,   605,     2,  w16mm_period         ; timeBeginPeriod(word)
W16EXPORT W16M_MMSYSTEM,   606,     2,  w16mm_period         ; timeEndPeriod(word)
W16EXPORT W16M_MMSYSTEM,   607,     0,  w16mm_time           ; timeGetTime()
W16EXPORT W16M_MMSYSTEM,   201,     0,  w16mm_monum          ; midiOutGetNumDevs()
W16EXPORT W16M_MMSYSTEM,   202,     8,  w16mm_mocaps         ; midiOutGetDevCaps(word ptr word)
W16EXPORT W16M_MMSYSTEM,   203,     8,  w16mm_woerr          ; midiOutGetErrorText(word ptr word)
W16EXPORT W16M_MMSYSTEM,   204,     18, w16mm_moopen         ; midiOutOpen(ptr word long long long)
W16EXPORT W16M_MMSYSTEM,   205,     2,  w16mm_moclose        ; midiOutClose(word)
W16EXPORT W16M_MMSYSTEM,   206,     8,  w16mm_moprep         ; midiOutPrepareHeader(word segptr word)
W16EXPORT W16M_MMSYSTEM,   207,     8,  w16mm_mounprep       ; midiOutUnprepareHeader(word segptr word)
W16EXPORT W16M_MMSYSTEM,   208,     6,  w16mm_moshort        ; midiOutShortMsg(word long)
W16EXPORT W16M_MMSYSTEM,   209,     8,  w16mm_molong         ; midiOutLongMsg(word segptr word)
W16EXPORT W16M_MMSYSTEM,   210,     2,  w16mm_moreset        ; midiOutReset(word)
W16EXPORT W16M_MMSYSTEM,   211,     6,  w16mm_nosup          ; midiOutGetVolume(word segptr)
W16EXPORT W16M_MMSYSTEM,   212,     6,  w16mm_nosup          ; midiOutSetVolume(word long)
W16EXPORT W16M_MMSYSTEM,   213,     10, w16mm_nosup          ; midiOutCachePatches(word word segptr word)
W16EXPORT W16M_MMSYSTEM,   214,     10, w16mm_nosup          ; midiOutCacheDrumPatches(word word segptr word)
W16EXPORT W16M_MMSYSTEM,   215,     6,  w16mm_moid           ; midiOutGetID(word ptr)
W16EXPORT W16M_MMSYSTEM,   216,     12, w16mm_nosup          ; midiOutMessage(word word long long)
W16EXPORT W16M_MMSYSTEM,   301,     0,  w16_ans0            ; midiInGetNumDevs()
W16EXPORT W16M_MMSYSTEM,   350,     0,  w16_ans0            ; auxGetNumDevs()
W16EXPORT W16M_MMSYSTEM,   401,     0,  w16mm_wonum          ; waveOutGetNumDevs()
W16EXPORT W16M_MMSYSTEM,   402,     8,  w16mm_wocaps         ; waveOutGetDevCaps(word ptr word)
W16EXPORT W16M_MMSYSTEM,   403,     8,  w16mm_woerr          ; waveOutGetErrorText(word ptr word)
W16EXPORT W16M_MMSYSTEM,   404,     22, w16mm_woopen         ; waveOutOpen(ptr word ptr long long long)
W16EXPORT W16M_MMSYSTEM,   405,     2,  w16mm_woclose        ; waveOutClose(word)
W16EXPORT W16M_MMSYSTEM,   406,     8,  w16mm_woprep         ; waveOutPrepareHeader(word segptr word)
W16EXPORT W16M_MMSYSTEM,   407,     8,  w16mm_wounprep       ; waveOutUnprepareHeader(word segptr word)
W16EXPORT W16M_MMSYSTEM,   408,     8,  w16mm_wowrite        ; waveOutWrite(word segptr word)
W16EXPORT W16M_MMSYSTEM,   409,     2,  w16mm_wopause        ; waveOutPause(word)
W16EXPORT W16M_MMSYSTEM,   410,     2,  w16mm_worestart      ; waveOutRestart(word)
W16EXPORT W16M_MMSYSTEM,   411,     2,  w16mm_woreset        ; waveOutReset(word)
W16EXPORT W16M_MMSYSTEM,   412,     8,  w16mm_wopos          ; waveOutGetPosition(word ptr word)
W16EXPORT W16M_MMSYSTEM,   413,     6,  w16mm_nosup          ; waveOutGetPitch(word ptr)
W16EXPORT W16M_MMSYSTEM,   414,     6,  w16mm_nosup          ; waveOutSetPitch(word long)
W16EXPORT W16M_MMSYSTEM,   415,     6,  w16mm_nosup          ; waveOutGetVolume(word ptr)
W16EXPORT W16M_MMSYSTEM,   416,     6,  w16mm_nosup          ; waveOutSetVolume(word long)
W16EXPORT W16M_MMSYSTEM,   417,     6,  w16mm_nosup          ; waveOutGetPlaybackRate(word ptr)
W16EXPORT W16M_MMSYSTEM,   418,     6,  w16mm_nosup          ; waveOutSetPlaybackRate(word long)
W16EXPORT W16M_MMSYSTEM,   419,     2,  w16mm_wobreak        ; waveOutBreakLoop(word)
W16EXPORT W16M_MMSYSTEM,   420,     6,  w16mm_woid           ; waveOutGetID(word ptr)
W16EXPORT W16M_MMSYSTEM,   421,     12, w16mm_nosup          ; waveOutMessage(word word long long)
W16EXPORT W16M_MMSYSTEM,   2,       6,  w16mm_sndplay        ; sndPlaySound(str word)
W16EXPORT W16M_MMSYSTEM,   501,     0,  w16mm_winum          ; waveInGetNumDevs()
W16EXPORT W16M_MMSYSTEM,   502,     8,  w16mm_wicaps         ; waveInGetDevCaps(word ptr word)
W16EXPORT W16M_MMSYSTEM,   503,     8,  w16mm_woerr          ; waveInGetErrorText(word ptr word)
W16EXPORT W16M_MMSYSTEM,   504,     22, w16mm_wiopen         ; waveInOpen(ptr word ptr long long long)
W16EXPORT W16M_MMSYSTEM,   505,     2,  w16mm_wiclose        ; waveInClose(word)
W16EXPORT W16M_MMSYSTEM,   506,     8,  w16mm_wiprep         ; waveInPrepareHeader(word segptr word)
W16EXPORT W16M_MMSYSTEM,   507,     8,  w16mm_wiunprep       ; waveInUnprepareHeader(word segptr word)
W16EXPORT W16M_MMSYSTEM,   508,     8,  w16mm_wiadd          ; waveInAddBuffer(word segptr word)
W16EXPORT W16M_MMSYSTEM,   509,     2,  w16mm_wistart        ; waveInStart(word)
W16EXPORT W16M_MMSYSTEM,   510,     2,  w16mm_wistop         ; waveInStop(word)
W16EXPORT W16M_MMSYSTEM,   511,     2,  w16mm_wireset        ; waveInReset(word)
W16EXPORT W16M_MMSYSTEM,   512,     8,  w16mm_wipos          ; waveInGetPosition(word ptr word)
W16EXPORT W16M_MMSYSTEM,   513,     6,  w16mm_wiid           ; waveInGetID(word ptr)
W16EXPORT W16M_MMSYSTEM,   514,     12, w16mm_nosup          ; waveInMessage(word word long long)
W16EXPORT W16M_MMSYSTEM,   706,     10, w16mm_mcierr         ; mciGetErrorString(long ptr word)
W16EXPORT W16M_MMSYSTEM,   701,     12, w16mm_mcicmd         ; mciSendCommand(word word long long)
W16EXPORT W16M_MMSYSTEM,   702,     12, w16mm_mcistr         ; mciSendString(str ptr word word)
W16EXPORT W16M_MMSYSTEM,   703,     4,  w16mm_mciid          ; mciGetDeviceID(str)
W16EXPORT W16M_MMSYSTEM,   712,     4,  w16mm_mciexec        ; mciExecute(str)
W16EXPORT W16M_MMSYSTEM,   714,     10, w16mm_mciyset        ; mciSetYieldProc(word segptr long)
W16EXPORT W16M_MMSYSTEM,   716,     6,  w16mm_mciyget        ; mciGetYieldProc(word ptr)
W16EXPORT W16M_MMSYSTEM,   1210,    12, w16mm_open           ; mmioOpen(str ptr long)
W16EXPORT W16M_MMSYSTEM,   1211,    4,  w16mm_close          ; mmioClose(word word)
W16EXPORT W16M_MMSYSTEM,   1212,    10, w16mm_read           ; mmioRead(word ptr long)
W16EXPORT W16M_MMSYSTEM,   1213,    10, w16mm_write          ; mmioWrite(word ptr long)
W16EXPORT W16M_MMSYSTEM,   1214,    8,  w16mm_seek           ; mmioSeek(word long word)
W16EXPORT W16M_MMSYSTEM,   1215,    8,  w16mm_ginfo          ; mmioGetInfo(word ptr word)
W16EXPORT W16M_MMSYSTEM,   1216,    8,  w16mm_sinfo          ; mmioSetInfo(word ptr word)
W16EXPORT W16M_MMSYSTEM,   1218,    4,  w16mm_flush          ; mmioFlush(word word)
W16EXPORT W16M_MMSYSTEM,   1219,    8,  w16mm_adv            ; mmioAdvance(word ptr word)
W16EXPORT W16M_MMSYSTEM,   1220,    6,  w16mm_fourcc         ; mmioStringToFOURCC(str word)
W16EXPORT W16M_MMSYSTEM,   1223,    12, w16mm_desc           ; mmioDescend(word ptr ptr word)
W16EXPORT W16M_MMSYSTEM,   1224,    8,  w16mm_asc            ; mmioAscend(word ptr word)
W16EXPORT W16M_MMSYSTEM,   1225,    8,  w16mm_create         ; mmioCreateChunk(word ptr word)
%endif
; File Manager 3.0 and Program Manager 3.0 (SPEC.md 124.27.1): the calls
; around MDI, in part 10. One program is one task until S21, nothing is ever
; dragged or system-modal, and real mode has no selectors and no DOS memory
; of its own to hand out
W16EXPORT W16M_KERNEL,     136,     2,  w16i_drvtype        ; GetDriveType(word)
W16EXPORT W16M_SYSTEM,     1,       4,  w16i_inqsys         ; InquireSystem(word word)
W16EXPORT W16M_KERNEL,     138,     2,  w16i_heapsp         ; GetHeapSpaces(word)
W16EXPORT W16M_KERNEL,     152,     0,  w16t_ntasks         ; GetNumTasks()
W16EXPORT W16M_KERNEL,     168,     6,  w16i_dresalloc      ; DirectResAlloc(word word word)
W16EXPORT W16M_KERNEL,     130,     4,  w16_ans1            ; FileCDR(ptr)
W16EXPORT W16M_KERNEL,     131,     0,  w16i_dosenv         ; GetDOSEnvironment()
%ifndef PKG_MEGA                    ; (the arm's are 124.31.6's, above)
W16EXPORT W16M_KERNEL,     175,     2,  w16_ans0            ; AllocSelector(word)
W16EXPORT W16M_KERNEL,     176,     2,  w16_ans0            ; FreeSelector(word)
%endif
W16EXPORT W16M_KERNEL,     180,     8,  w16i_lpadd          ; LongPtrAdd(long long)
%ifndef PKG_MEGA                    ; (the arm's are 124.31.6's, above)
W16EXPORT W16M_KERNEL,     184,     4,  w16_ans0            ; GlobalDOSAlloc(long)
W16EXPORT W16M_KERNEL,     185,     2,  w16_ans0            ; GlobalDOSFree(word)
%endif
W16EXPORT W16M_USER,       7,       6,  w16i_exitwin        ; ExitWindows(long word)
W16EXPORT W16M_USER,       188,     2,  w16_ans0            ; SetSysModalWindow(word)
W16EXPORT W16M_USER,       270,     4,  w16i_findatom       ; GlobalFindAtom(str)
W16EXPORT W16M_USER,       433,     2,  w16i_isalpha        ; IsCharAlpha(word)
W16EXPORT W16M_USER,       434,     2,  w16i_isalnum        ; IsCharAlphaNumeric(word)
W16EXPORT W16M_USER,       437,     6,  w16i_upbuff         ; AnsiUpperBuff(str word)
W16EXPORT W16M_USER,       455,     6,  w16i_iconid         ; GetIconID(word long)
W16EXPORT W16M_USER,       456,     4,  w16i_ichandler      ; LoadIconHandler(word word)
W16EXPORT W16M_USER,       445,     12, w16i_defframe       ; DefFrameProc(word word word word long)
W16EXPORT W16M_USER,       447,     10, w16i_defchild       ; DefMDIChildProc(word word word long)
W16EXPORT W16M_USER,       451,     6,  w16i_mdiaccel       ; TranslateMDISysAccel(word ptr)
W16EXPORT W16M_USER,       408,     14, w16i_cursorind      ; CreateCursorIconIndirect(word ptr ptr ptr)
W16EXPORT W16M_USER,       459,     16, w16i_dumpicon       ; DumpIcon(segptr ptr ptr ptr)
W16EXPORT W16M_USER,       460,     10, w16i_getiwp         ; GetInternalWindowPos(word ptr ptr)
W16EXPORT W16M_USER,       461,     12, w16i_setiwp         ; SetInternalWindowPos(word word ptr ptr)
W16EXPORT W16M_USER,       462,     4,  w16i_calcscroll     ; CalcChildScroll(word word)
W16EXPORT W16M_USER,       463,     10, w16i_scrollkids     ; ScrollChildren(word word word long)
W16EXPORT W16M_USER,       458,     2,  w16_ans1            ; DestroyCursor(word)
W16EXPORT W16M_USER,       464,     12, w16_ans0            ; DragObject(word word word word word word)
W16EXPORT W16M_KERNEL,     320,     2,  w16t_istask         ; IsTask(word)
W16EXPORT W16M_USER,       224,     2,  w16t_wndtask        ; GetWindowTask(word)
W16EXPORT W16M_USER,       116,     10, w16t_postapp        ; PostAppMessage(word word word long)
W16EXPORT W16M_KERNEL,     166,     6,  w16t_winexec        ; WinExec(str word)
W16EXPORT W16M_KERNEL,     45,      8,  w16t_loadmod        ; LoadModule(str ptr)
; Windows 3.1's Write, Sound Recorder and Media Player, and a setup
; program's bootstrap (SPEC.md 124.33.1): part 9's, w16w31.inc's
W16EXPORT W16M_KERNEL,     310,     2,  w16n_lhdelta        ; LocalHandleDelta(word)
W16EXPORT W16M_KERNEL,     72,      8,  w16i_atomname       ; GetAtomName(word ptr word)
W16EXPORT W16M_KERNEL,     73,      2,  w16wp_atomhdl       ; GetAtomHandle(word)
W16EXPORT W16M_KERNEL,     107,     2,  w16_ans0            ; SetErrorMode(word)
W16EXPORT W16M_USER,       221,     20, w16n_scrolldc       ; ScrollDC(word s_word s_word ptr ptr word ptr)
W16EXPORT W16M_USER,       370,     6,  w16n_getwpl         ; GetWindowPlacement(word ptr)
W16EXPORT W16M_USER,       266,     2,  w16_ans1            ; SetMessageQueue(word)
W16EXPORT W16M_GDI,        127,     2,  w16_ans1            ; DeleteMetaFile(word)
W16EXPORT W16M_KERNEL,     349,     10, w16n_hread          ; _hread(word segptr long)
W16EXPORT W16M_KERNEL,     348,     12, w16n_hmemcpy        ; hmemcpy(ptr ptr long)
W16EXPORT W16M_KERNEL,     353,     10, w16n_strcpyn        ; lstrcpyn(segptr str word)
W16EXPORT W16M_USER,       404,     10, w16n_clsinfo        ; GetClassInfo(word segstr ptr)
W16EXPORT W16M_USER,       373,     12, w16n_subrect        ; SubtractRect(ptr ptr ptr)
W16EXPORT W16M_USER,       290,     10, w16n_redraw         ; RedrawWindow(word ptr word word)
W16EXPORT W16M_USER,       438,     6,  w16i_lowbuff        ; AnsiLowerBuff(str word)
W16EXPORT W16M_GDI,        373,     4,  w16_ans0            ; SetSystemPaletteUse(word word): SYSPAL_ERROR,
                                                                ;   no palette device here (124.25.23)
W16EXPORT W16M_GDI,        375,     10, w16_ans0            ; GetSystemPaletteEntries(word word word ptr)
W16EXPORT W16M_GDI,        471,     12, w16n_textpt         ; GetTextExtentPoint(word ptr s_word ptr)
W16EXPORT W16M_GDI,        483,     10, w16n_movetoex       ; MoveToEx(word s_word s_word ptr)
W16EXPORT W16M_GDI,        124,     4,  w16_ans0            ; GetMetaFile(str)
W16EXPORT W16M_GDI,        94,      2,  w16n_getvext        ; GetViewportExt(word)
W16EXPORT W16M_GDI,        95,      2,  w16n_getvorg        ; GetViewportOrg(word)
W16EXPORT W16M_GDI,        96,      2,  w16n_getwext        ; GetWindowExt(word)
W16EXPORT W16M_GDI,        353,     2,  w16_ans0            ; GetAspectRatioFilter(word)
%define w16dcf_w16n_textpt
%define w16mdc_w16n_textpt
%define w16mdc_w16n_movetoex
%define w16mdc_w16n_getvext
%define w16mdc_w16n_getvorg
%define w16mdc_w16n_getwext
W16EXPORT W16M_USER,       271,     8,  w16i_atomname       ; GlobalGetAtomName(word ptr word)
; the segment equates, real mode's paragraphs (SPEC.md 124.27.1): bound by
; the loader to their values, as __AHINCR is (w16l_segv, in that order)
%assign W16_SEGROWP W16NX       ; ONE number for both (a row put between two
W16_SEGROW equ W16_SEGROWP      ;   assignments of it moved every equate)
W16EXPORT W16M_KERNEL,     173,     0,  w16x_never          ; __ROMBIOS
W16EXPORT W16M_KERNEL,     183,     0,  w16x_never          ; __0000H
W16EXPORT W16M_KERNEL,     193,     0,  w16x_never          ; __0040H
W16EXPORT W16M_KERNEL,     174,     0,  w16x_never          ; __A000H
W16EXPORT W16M_KERNEL,     181,     0,  w16x_never          ; __B000H
W16EXPORT W16M_KERNEL,     182,     0,  w16x_never          ; __B800H
W16EXPORT W16M_KERNEL,     195,     0,  w16x_never          ; __C000H
W16EXPORT W16M_KERNEL,     179,     0,  w16x_never          ; __D000H
W16EXPORT W16M_KERNEL,     190,     0,  w16x_never          ; __E000H
W16EXPORT W16M_KERNEL,     194,     0,  w16x_never          ; __F000H
%if W16NX - W16_SEGROWP != W16_NSEGVP
  %error "w16l_segv and the segment equates' rows disagree"
%endif
; FROM HERE ON A ROW IS NAMED BY ITS POSITION (W16_D3ROW, W16_WFROW, W16_AHROW
; and W16_FPROW are W16NX at the line before them, and the rows after each are
; counted from it): a new row goes ABOVE this comment. GetWindowsDirectory put
; between W16_AHROW and __AHINCR was bound as the constant 1000h.
; two bound by the loader to something other than a gate stub (w16_reloc1):
; DOS3Call to int 21h itself, __WINFLAGS to its value (SPEC.md 124.15.3)
W16_D3ROW equ W16NX
W16EXPORT W16M_KERNEL,     102,     0,  w16k_dos3call       ; DOS3Call() -register
W16_WFROW equ W16NX
W16EXPORT W16M_KERNEL,     178,     0,  w16k_getwinflags    ; __WINFLAGS, an equate
; the huge-pointer equates, real mode's values (SPEC.md 124.20.3)
W16_AHROW equ W16NX
W16EXPORT W16M_KERNEL,     114,     0,  w16x_never          ; __AHINCR = 1000h
W16EXPORT W16M_KERNEL,     113,     0,  w16x_never          ; __AHSHIFT = 12
; and __FPMATH to the emulator's or the coprocessor's (SPEC.md 124.5.2)
W16_FPROW equ W16NX
W16EXPORT W16M_WIN87EM,    1,       0,  w16x_never          ; __FPMATH() -register
W16EXPORT W16M_USER,       1,       12, w16u_msgbox         ; MessageBox(word str str word)
W16EXPORT W16M_USER,       5,       2,  w16u_initapp        ; InitApp(word)
W16EXPORT W16M_USER,       6,       2,  w16u_postquit       ; PostQuitMessage(word)
W16EXPORT W16M_USER,       10,      10, w16u_settimer       ; SetTimer(word word word segptr)
W16EXPORT W16M_USER,       12,      4,  w16u_killtimer      ; KillTimer(word word)
W16EXPORT W16M_USER,       13,      0,  w16u_tickcount      ; GetTickCount()
W16EXPORT W16M_USER,       15,      0,  w16u_tickcount      ; GetCurrentTime()
W16EXPORT W16M_USER,       18,      2,  w16u_setcapture     ; SetCapture(word)
W16EXPORT W16M_USER,       19,      0,  w16u_relcapture     ; ReleaseCapture()
W16EXPORT W16M_USER,       22,      2,  w16u_setfocus       ; SetFocus(word)
W16EXPORT W16M_USER,       23,      0,  w16u_getfocus       ; GetFocus()
W16EXPORT W16M_USER,       28,      6,  w16u_c2s            ; ClientToScreen(word ptr)
W16EXPORT W16M_USER,       29,      6,  w16u_s2c            ; ScreenToClient(word ptr)
W16EXPORT W16M_USER,       31,      2,  w16u_isiconic       ; IsIconic(word)
W16EXPORT W16M_USER,       45,      2,  w16u_totop          ; BringWindowToTop(word)
W16EXPORT W16M_USER,       50,      8,  w16u_findwnd        ; FindWindow(str str)
W16EXPORT W16M_USER,       130,     6,  w16u_setclsword     ; SetClassWord(word s_word word)
W16EXPORT W16M_USER,       175,     6,  w16u_loadbmp        ; LoadBitmap(word str)
W16EXPORT W16M_USER,       286,     0,  w16u_desktop        ; GetDesktopWindow()
W16EXPORT W16M_USER,       287,     2,  w16u_lastpopup      ; GetLastActivePopup(word)
W16EXPORT W16M_USER,       32,      6,  w16u_getwrect       ; GetWindowRect(word ptr)
W16EXPORT W16M_USER,       33,      6,  w16u_clientrect     ; GetClientRect(word ptr)
W16EXPORT W16M_USER,       34,      4,  w16u_enable         ; EnableWindow(word word)
W16EXPORT W16M_USER,       35,      2,  w16u_isenabled      ; IsWindowEnabled(word)
W16EXPORT W16M_USER,       36,      8,  w16u_getwtext       ; GetWindowText(word segptr word)
W16EXPORT W16M_USER,       37,      6,  w16u_setwtext       ; SetWindowText(word segstr)
W16EXPORT W16M_USER,       38,      2,  w16u_getwtlen       ; GetWindowTextLength(word)
W16EXPORT W16M_USER,       39,      6,  w16u_beginpaint     ; BeginPaint(word ptr)
W16EXPORT W16M_USER,       40,      6,  w16u_endpaint       ; EndPaint(word ptr)
W16EXPORT W16M_USER,       41,      30, w16u_createwnd      ; CreateWindow(str str long s_word x4 word word word segptr)
W16EXPORT W16M_USER,       42,      4,  w16u_showwnd        ; ShowWindow(word word)
W16EXPORT W16M_USER,       53,      2,  w16u_destroywnd     ; DestroyWindow(word)
W16EXPORT W16M_USER,       46,      2,  w16u_getparent      ; GetParent(word)
W16EXPORT W16M_USER,       47,      2,  w16u_iswindow       ; IsWindow(word)
W16EXPORT W16M_USER,       48,      4,  w16u_ischild        ; IsChild(word word)
W16EXPORT W16M_USER,       49,      2,  w16u_isvisible      ; IsWindowVisible(word)
W16EXPORT W16M_USER,       56,      12, w16u_movewnd        ; MoveWindow(word word word word word word)
W16EXPORT W16M_USER,       57,      4,  w16u_regclass       ; RegisterClass(ptr)
W16EXPORT W16M_USER,       66,      2,  w16u_getdc          ; GetDC(word)
W16EXPORT W16M_USER,       68,      4,  w16u_releasedc      ; ReleaseDC(word word)
W16EXPORT W16M_USER,       72,      12, w16u_setrect        ; SetRect(ptr s_word s_word s_word s_word)
W16EXPORT W16M_USER,       76,      8,  w16u_ptinrect       ; PtInRect(ptr long)
W16EXPORT W16M_USER,       81,      8,  w16u_fillrect       ; FillRect(word ptr word)
W16EXPORT W16M_USER,       87,      12, w16u_dlgbox         ; DialogBox(word str word segptr)
W16EXPORT W16M_USER,       88,      4,  w16u_enddlg         ; EndDialog(word s_word)
W16EXPORT W16M_USER,       89,      12, w16u_credlg         ; CreateDialog(word str word segptr)
W16EXPORT W16M_USER,       90,      6,  w16u_isdlgmsg       ; IsDialogMessage(word segptr)
W16EXPORT W16M_USER,       91,      4,  w16u_getdlgitem     ; GetDlgItem(word word)
W16EXPORT W16M_USER,       92,      8,  w16u_setdlgtext     ; SetDlgItemText(word word segstr)
W16EXPORT W16M_USER,       93,      10, w16u_getdlgtext     ; GetDlgItemText(word word segptr word)
W16EXPORT W16M_USER,       94,      8,  w16u_setdlgint      ; SetDlgItemInt(word word word word)
W16EXPORT W16M_USER,       95,      10, w16u_getdlgint      ; GetDlgItemInt(word s_word ptr word)
W16EXPORT W16M_USER,       96,      8,  w16u_checkradio     ; CheckRadioButton(word word word word)
W16EXPORT W16M_USER,       97,      6,  w16u_checkdlg       ; CheckDlgButton(word word word)
W16EXPORT W16M_USER,       98,      4,  w16u_isdlgcheck     ; IsDlgButtonChecked(word word)
W16EXPORT W16M_USER,       101,     12, w16u_senddlgmsg     ; SendDlgItemMessage(word word word word long)
W16EXPORT W16M_USER,       103,     6,  w16u_mapdlgrect     ; MapDialogRect(word ptr)
W16EXPORT W16M_USER,       104,     2,  w16u_beep           ; MessageBeep(word)
W16EXPORT W16M_USER,       107,     10, w16u_defproc        ; DefWindowProc(word word word long)
W16EXPORT W16M_USER,       122,     14, w16u_callwndproc    ; CallWindowProc(segptr word word word long)
W16EXPORT W16M_USER,       133,     4,  w16u_getwword       ; GetWindowWord(word s_word)
W16EXPORT W16M_USER,       134,     6,  w16u_setwword       ; SetWindowWord(word s_word word)
W16EXPORT W16M_USER,       135,     4,  w16u_getwlong       ; GetWindowLong(word s_word)
W16EXPORT W16M_USER,       136,     8,  w16u_setwlong       ; SetWindowLong(word s_word long)
W16EXPORT W16M_USER,       218,     10, w16u_dlgboxind      ; DialogBoxIndirect(word word word segptr)
W16EXPORT W16M_USER,       219,     12, w16u_credlgind      ; CreateDialogIndirect(word segptr word segptr)
W16EXPORT W16M_USER,       227,     6,  w16u_nextgroup      ; GetNextDlgGroupItem(word word word)
W16EXPORT W16M_USER,       228,     6,  w16u_nexttab        ; GetNextDlgTabItem(word word word)
W16EXPORT W16M_USER,       239,     16, w16u_dlgboxp        ; DialogBoxParam(word str word segptr long)
W16EXPORT W16M_USER,       240,     14, w16u_dlgboxindp     ; DialogBoxIndirectParam(word word word segptr long)
W16EXPORT W16M_USER,       241,     16, w16u_credlgp        ; CreateDialogParam(word str word segptr long)
W16EXPORT W16M_USER,       242,     16, w16u_credlgindp     ; CreateDialogIndirectParam(word segptr word segptr long)
W16EXPORT W16M_USER,       243,     0,  w16u_dlgunits       ; GetDialogBaseUnits()
W16EXPORT W16M_USER,       277,     2,  w16u_ctrlid         ; GetDlgCtrlID(word)
W16_XDDP equ W16NX                ; DefDlgProc's row: bound to slot W16_DDPROW
W16EXPORT W16M_USER,       308,     10, w16u_defdlgproc     ; DefDlgProc(word word word long)
W16EXPORT W16M_USER,       108,     10, w16u_getmsg         ; GetMessage(ptr word word word)
W16EXPORT W16M_USER,       109,     12, w16u_peekmsg        ; PeekMessage(ptr word word word word)
W16EXPORT W16M_USER,       110,     10, w16u_postmsg        ; PostMessage(word word word long)
W16EXPORT W16M_USER,       111,     10, w16u_sendmsg        ; SendMessage(word word word long)
W16EXPORT W16M_USER,       113,     4,  w16u_translate      ; TranslateMessage(ptr)
W16EXPORT W16M_USER,       114,     4,  w16u_dispatch       ; DispatchMessage(ptr)
W16EXPORT W16M_USER,       124,     2,  w16u_updatewnd      ; UpdateWindow(word)
W16EXPORT W16M_USER,       125,     8,  w16u_invalrect      ; InvalidateRect(word ptr word)
W16EXPORT W16M_USER,       127,     6,  w16u_validrect      ; ValidateRect(word ptr)
W16EXPORT W16M_USER,       171,     12, w16u_winhelp        ; WinHelp(word str word long)
W16EXPORT W16M_USER,       173,     6,  w16u_loadcursor     ; LoadCursor(word str)
W16EXPORT W16M_USER,       174,     6,  w16u_loadicon       ; LoadIcon(word str)
W16EXPORT W16M_USER,       176,     10, w16u_loadstr        ; LoadString(word word ptr s_word)
W16EXPORT W16M_USER,       150,     6,  w16u_loadmenu       ; LoadMenu(word str)
W16EXPORT W16M_USER,       151,     0,  w16u_createmenu     ; CreateMenu()
W16EXPORT W16M_USER,       152,     2,  w16u_destroymenu    ; DestroyMenu(word)
W16EXPORT W16M_USER,       153,     12, w16u_changemenu     ; ChangeMenu(word word segstr word word)
W16EXPORT W16M_USER,       154,     6,  w16u_checkmenu      ; CheckMenuItem(word word word)
W16EXPORT W16M_USER,       155,     6,  w16u_enablemenu     ; EnableMenuItem(word word word)
W16EXPORT W16M_USER,       156,     4,  w16u_sysmenu        ; GetSystemMenu(word word)
W16EXPORT W16M_USER,       157,     2,  w16u_getmenu        ; GetMenu(word)
W16EXPORT W16M_USER,       158,     4,  w16u_setmenu        ; SetMenu(word word)
W16EXPORT W16M_USER,       159,     4,  w16u_getsubmenu     ; GetSubMenu(word word)
W16EXPORT W16M_USER,       160,     2,  w16u_drawmenubar    ; DrawMenuBar(word)
W16EXPORT W16M_USER,       161,     12, w16u_menustring     ; GetMenuString(word word ptr s_word word)
W16EXPORT W16M_USER,       177,     6,  w16u_loadaccel      ; LoadAccelerators(word str)
W16EXPORT W16M_USER,       178,     8,  w16u_transaccel     ; TranslateAccelerator(word word ptr)
W16EXPORT W16M_USER,       179,     2,  w16u_sysmet         ; GetSystemMetrics(s_word)
W16EXPORT W16M_USER,       180,     2,  w16u_syscolor       ; GetSysColor(word)
W16EXPORT W16M_USER,       220,     4,  w16u_loadmenuind    ; LoadMenuIndirect(segptr)
W16EXPORT W16M_USER,       232,     14, w16u_setwndpos      ; SetWindowPos(word word word word word word word)
W16EXPORT W16M_USER,       250,     6,  w16u_menustate      ; GetMenuState(word word word)
W16EXPORT W16M_USER,       263,     2,  w16u_menucount      ; GetMenuItemCount(word)
W16EXPORT W16M_USER,       264,     4,  w16u_menuitemid     ; GetMenuItemID(word word)
W16EXPORT W16M_USER,       69,      2,  w16u_setcursor      ; SetCursor(word)
W16EXPORT W16M_USER,       71,      2,  w16u_showcursor     ; ShowCursor(word)
W16EXPORT W16M_USER,       137,     2,  w16u_opencb         ; OpenClipboard(word)
W16EXPORT W16M_USER,       138,     0,  w16u_closecb        ; CloseClipboard()
W16EXPORT W16M_USER,       139,     0,  w16u_emptycb        ; EmptyClipboard()
W16EXPORT W16M_USER,       140,     0,  w16u_getcbown       ; GetClipboardOwner()
W16EXPORT W16M_USER,       141,     4,  w16u_setcbdata      ; SetClipboardData(word word)
W16EXPORT W16M_USER,       142,     2,  w16u_getcbdata      ; GetClipboardData(word)
W16EXPORT W16M_USER,       143,     0,  w16u_countcbfmt     ; CountClipboardFormats()
W16EXPORT W16M_USER,       144,     2,  w16u_enumcbfmt      ; EnumClipboardFormats(word)
W16EXPORT W16M_USER,       193,     2,  w16u_iscbfmt        ; IsClipboardFormatAvailable(word)
W16EXPORT W16M_USER,       430,     8,  w16u_lstrcmp        ; lstrcmp(str str)
W16EXPORT W16M_USER,       431,     4,  w16u_ansiup         ; AnsiUpper(segstr)
W16EXPORT W16M_USER,       432,     4,  w16u_ansilow        ; AnsiLower(segstr)
W16EXPORT W16M_USER,       471,     8,  w16u_lstrcmpi       ; lstrcmpi(str str)
W16EXPORT W16M_USER,       472,     4,  w16u_ansinext       ; AnsiNext(segptr)
W16EXPORT W16M_USER,       473,     8,  w16u_ansiprev       ; AnsiPrev(segptr segptr)
W16EXPORT W16M_USER,       420,     0,  w16u_wsprintf       ; wsprintf(ptr str ...), cdecl
W16EXPORT W16M_USER,       421,     12, w16u_wvsprintf      ; wvsprintf(ptr str ptr)
W16EXPORT W16M_USER,       410,     12, w16u_insertmenu     ; InsertMenu(word word word word segptr)
W16EXPORT W16M_USER,       411,     10, w16u_appendmenu     ; AppendMenu(word word word segptr)
W16EXPORT W16M_USER,       412,     6,  w16u_removemenu     ; RemoveMenu(word word word)
W16EXPORT W16M_USER,       413,     6,  w16u_deletemenu     ; DeleteMenu(word word word)
W16EXPORT W16M_USER,       414,     12, w16u_modifymenu     ; ModifyMenu(word word word word segptr)
W16EXPORT W16M_USER,       415,     0,  w16u_createmenu     ; CreatePopupMenu()
W16EXPORT W16M_GDI,        4,       4,  w16g_setrop2        ; SetROP2(word word)
W16EXPORT W16M_GDI,        9,       6,  w16g_settextcol     ; SetTextColor(word long)
W16EXPORT W16M_GDI,        19,      6,  w16g_lineto         ; LineTo(word s_word s_word)
W16EXPORT W16M_GDI,        20,      6,  w16g_moveto         ; MoveTo(word s_word s_word)
W16EXPORT W16M_GDI,        27,      10, w16g_rect           ; Rectangle(word s_word x4)
W16EXPORT W16M_GDI,        28,      14, w16g_roundrect      ; RoundRect(word s_word x6)
W16EXPORT W16M_GDI,        31,      10, w16g_setpixel       ; SetPixel(word s_word s_word long)
W16EXPORT W16M_GDI,        33,      12, w16g_textout        ; TextOut(word s_word s_word str word)
W16EXPORT W16M_GDI,        34,      20, w16g_bitblt         ; BitBlt(word s_word x4 word s_word s_word long)
W16EXPORT W16M_GDI,        35,      24, w16g_stretch        ; StretchBlt(word s_word x4 word s_word x4 long)
W16EXPORT W16M_GDI,        52,      2,  w16g_cmpdc          ; CreateCompatibleDC(word)
W16EXPORT W16M_GDI,        68,      2,  w16g_deldc          ; DeleteDC(word)
W16EXPORT W16M_GDI,        82,      8,  w16g_getobj         ; GetObject(word s_word ptr)
W16EXPORT W16M_GDI,        442,     20, w16g_credib         ; CreateDIBitmap(word ptr long ptr ptr word)
W16EXPORT W16M_GDI,        45,      4,  w16g_select         ; SelectObject(word word)
W16EXPORT W16M_GDI,        61,      8,  w16g_createpen      ; CreatePen(s_word s_word long)
W16EXPORT W16M_GDI,        66,      4,  w16g_solidbrush     ; CreateSolidBrush(long)
W16EXPORT W16M_GDI,        69,      2,  w16g_delobj         ; DeleteObject(word)
W16EXPORT W16M_GDI,        80,      4,  w16g_devcaps        ; GetDeviceCaps(word s_word)
W16EXPORT W16M_GDI,        87,      2,  w16g_stock          ; GetStockObject(word)
W16EXPORT W16M_GDI,        91,      8,  w16g_textext        ; GetTextExtent(word ptr s_word)
W16EXPORT W16M_GDI,        93,      6,  w16g_textmet        ; GetTextMetrics(word ptr)
W16EXPORT W16M_GDI,        443,     28, w16g_setdib         ; SetDIBitsToDevice(word s_word x6 word word ptr ptr word)
; what CLOCK and REVERSI call (SPEC.md 124.17, w16acc.inc)
W16EXPORT W16M_KERNEL,     48,      2,  w16k_getmodu        ; GetModuleUsage(word)
W16EXPORT W16M_KERNEL,     54,      6,  w16_ans0            ; GetInstanceData(word word word)
W16EXPORT W16M_USER,       70,      4,  w16u_setcurpos      ; SetCursorPos(word word)
W16EXPORT W16M_USER,       77,      8,  w16u_offrect        ; OffsetRect(ptr s_word s_word)
W16EXPORT W16M_USER,       78,      8,  w16u_infrect        ; InflateRect(ptr s_word s_word)
W16EXPORT W16M_USER,       106,     2,  w16u_getkeystate    ; GetKeyState(word)
W16EXPORT W16M_USER,       249,     2,  w16u_getkeystate    ; GetAsyncKeyState(word)
W16EXPORT W16M_USER,       244,     8,  w16u_eqrect         ; EqualRect(ptr ptr)
W16EXPORT W16M_USER,       454,     14, w16u_adjrectex      ; AdjustWindowRectEx(ptr long word long)
W16EXPORT W16M_USER,       512,     12, w16u_wnetno         ; WNetGetConnection(ptr ptr ptr)
W16EXPORT W16M_USER,       513,     2,  w16u_wnetcaps       ; WNetGetCaps(word)
W16EXPORT W16M_USER,       514,     2,  w16u_wnetno         ; WNetDeviceMode(word)
W16EXPORT W16M_USER,       515,     8,  w16u_wnetno         ; WNetBrowseDialog(word word ptr)
W16EXPORT W16M_USER,       516,     8,  w16u_wnetno         ; WNetGetUser(ptr ptr)
W16EXPORT W16M_USER,       517,     12, w16u_wnetno         ; WNetAddConnection(str str str)
W16EXPORT W16M_USER,       518,     6,  w16u_wnetno         ; WNetCancelConnection(str word)
W16EXPORT W16M_USER,       519,     4,  w16u_wnetno         ; WNetGetError(ptr)
W16EXPORT W16M_USER,       520,     10, w16u_wnetno         ; WNetGetErrorText(word ptr ptr)
W16EXPORT W16M_GDI,        1,       6,  w16g_setbkcol       ; SetBkColor(word long)
W16EXPORT W16M_GDI,        2,       4,  w16g_setbkmode      ; SetBkMode(word word)
W16EXPORT W16M_GDI,        24,      10, w16g_ellipse        ; Ellipse(word s_word x4)
W16EXPORT W16M_GDI,        29,      14, w16g_patblt         ; PatBlt(word s_word x4 long)
W16EXPORT W16M_GDI,        48,      12, w16g_crebmp         ; CreateBitmap(word word word word ptr)
W16EXPORT W16M_GDI,        53,      16, w16g_credc          ; CreateDC(str str str ptr)
W16EXPORT W16M_GDI,        57,      4,  w16g_crefont        ; CreateFontIndirect(ptr)
W16EXPORT W16M_GDI,        56,      30, w16g_crefont        ; CreateFont(s_word x5 word x8 str)
W16EXPORT W16M_GDI,        60,      2,  w16g_patbrush       ; CreatePatternBrush(word)
W16EXPORT W16M_GDI,        119,     4,  w16_ans0            ; AddFontResource(str)
W16EXPORT W16M_GDI,        136,     4,  w16_ans0            ; RemoveFontResource(str)
W16EXPORT W16M_GDI,        150,     2,  w16_ans1            ; UnrealizeObject(word)
W16EXPORT W16M_GDI,        154,     6,  w16g_nearcol        ; GetNearestColor(word long)
W16EXPORT W16M_GDI,        346,     4,  w16g_settalign      ; SetTextAlign(word word)
W16EXPORT W16M_GDI,        351,     22, w16g_exttext        ; ExtTextOut(word s_word s_word word ptr ptr word ptr)
W16EXPORT W16M_USER,       84,      8,  w16u_drawicon       ; DrawIcon(word s_word s_word word)
; what Solitaire calls (SPEC.md 124.20.4, w16draw.inc)
W16EXPORT W16M_USER,       74,      8,  w16u_copyrect       ; CopyRect(ptr ptr)
W16EXPORT W16M_USER,       79,      12, w16u_isectrect      ; IntersectRect(ptr ptr ptr)
W16EXPORT W16M_USER,       82,      6,  w16u_invrect        ; InvertRect(word ptr)
W16EXPORT W16M_USER,       83,      8,  w16u_framerect      ; FrameRect(word ptr word)
W16EXPORT W16M_USER,       85,      14, w16u_drawtext       ; DrawText(word str s_word ptr word)
W16EXPORT W16M_USER,       118,     4,  w16u_regmsg         ; RegisterWindowMessage(str)
W16EXPORT W16M_USER,       102,     10, w16u_adjrect        ; AdjustWindowRect(ptr long word)
W16EXPORT W16M_USER,       59,      2,  w16u_setactive      ; SetActiveWindow(word)
W16EXPORT W16M_GDI,        100,     16, w16g_linedda        ; LineDDA(s_word s_word s_word s_word segptr long)
W16EXPORT W16M_GDI,        103,     6,  w16g_ptvisible      ; PtVisible(word s_word s_word)
W16EXPORT W16M_GDI,        148,     6,  w16g_setbrorg       ; SetBrushOrg(word s_word s_word)
W16EXPORT W16M_GDI,        51,      6,  w16g_cmpbmp         ; CreateCompatibleBitmap(word word word)
W16EXPORT W16M_GDI,        79,      2,  w16g_getdcorg       ; GetDCOrg(word)
W16EXPORT W16M_GDI,        83,      6,  w16g_getpixel       ; GetPixel(word s_word s_word)
W16EXPORT W16M_USER,       457,     2,  w16u_destroyicon    ; DestroyIcon(word)
W16EXPORT W16M_USER,       129,     4,  w16u_getclsw        ; GetClassWord(word s_word)
W16EXPORT W16M_USER,       131,     4,  w16u_getclsw        ; GetClassLong(word s_word)
W16EXPORT W16M_USER,       187,     0,  w16u_endmenu        ; EndMenu()
W16EXPORT W16M_USER,       237,     6,  w16g_getupdrgn      ; GetUpdateRgn(word word word)
W16EXPORT W16M_USER,       259,     2,  w16_ans1            ; BeginDeferWindowPos(s_word): a handle, 1
W16EXPORT W16M_USER,       260,     16, w16u_setwndpos      ; DeferWindowPos(word x2 s_word x4 word): SetWindowPos's, at once
W16EXPORT W16M_USER,       261,     2,  w16_ans1            ; EndDeferWindowPos(word): TRUE
W16EXPORT W16M_USER,       407,     18, w16i_createicon     ; CreateIcon(word x5 ptr ptr)
W16EXPORT W16M_USER,       416,     16, w16u_trackpop       ; TrackPopupMenu(word word s_word x3 word ptr): part 11 (124.25.16)
W16EXPORT W16M_KEYBOARD,   132,     0,  w16kb_codepage      ; GetKBCodePage()
W16EXPORT W16M_KEYBOARD,   6,       8,  w16kb_oem2ansi      ; OemToAnsi(str ptr)
W16EXPORT W16M_SOUND,      1,       0,  w16s_open           ; OpenSound()
W16EXPORT W16M_SOUND,      2,       0,  w16s_close          ; CloseSound()
W16EXPORT W16M_SOUND,      4,       8,  w16s_note           ; SetVoiceNote(word word word word)
W16EXPORT W16M_SOUND,      5,       10, w16s_accent         ; SetVoiceAccent(word word word word word)
W16EXPORT W16M_SOUND,      9,       0,  w16s_start          ; StartSound()
W16EXPORT W16M_SOUND,      10,      0,  w16s_stop           ; StopSound()
W16EXPORT W16M_SHELL,      22,      12, w16sh_about         ; ShellAbout(word str str word)
W16_NX equ W16NX                  ; the rows, as a symbol: the loader part is
                                  ;   read before this file (SPEC.md 124.19.1)

; The eight slots the image names its stubs by (SPEC.md 124.19.1): rows of the
; bind table no program's import table can reach, written by w16_bindinit
; before the first import is bound. Emitted with the rows (win16.asm's end).
%macro W16FIXED 2               ; argument bytes, handler
%xdefine w16f_a_%[W16NF] %1
%xdefine w16f_p_%[W16NF] %2
%assign W16NF W16NF + 1
%endmacro
%assign W16NF 0
W16FIXED 10, w16_ctlrow         ; W16_CTLROW: a control's window procedure
W16FIXED 0,  w16_cbdone         ; W16_CBROW: the callee's way back
W16FIXED 0,  w16x_lacks         ; W16_X87ROW: an x87 instruction it lacks
W16FIXED 10, w16u_defdlgproc    ; W16_DDPROW: DefDlgProc (W16_XDDP's handler)
W16FIXED 0,  w16_lmgo           ; W16_LMROW: the libraries' LibMain (124.23.4)
W16FIXED 0,  w16_segld          ; W16_SLROW: a discarded segment's thunk (124.26.2)
W16FIXED 30, w16u_createwnd     ; W16_CWROW: CreateWindow, for WM_MDICREATE
W16FIXED 2,  w16u_destroywnd    ; W16_DWROW: DestroyWindow, for WM_MDIDESTROY
W16FIXED 10, w16_ctlkrow        ; W16_CTLK + W16Q_BUTTON .. W16Q_COMBO
W16FIXED 10, w16_ctlkrow        ; W16_CTLK + W16Q_BUTTON .. W16Q_COMBO
W16FIXED 10, w16_ctlkrow        ; W16_CTLK + W16Q_BUTTON .. W16Q_COMBO
W16FIXED 10, w16_ctlkrow        ; W16_CTLK + W16Q_BUTTON .. W16Q_COMBO
W16FIXED 10, w16_ctlkrow        ; W16_CTLK + W16Q_BUTTON .. W16Q_COMBO
W16FIXED 10, w16_ctlkrow        ; W16_CTLK + W16Q_BUTTON .. W16Q_COMBO
W16FIXED 10, w16_ctlkrow        ; W16_CTLK + W16Q_BUTTON .. W16Q_COMBO
%if W16NF != W16_NFIXED
  %error "W16FIXED: one row a fixed slot"
%endif

; The stubs: slot k is `call w16_gstub` and a pad byte, W16_STUBSZ = 4, so a
; stub's address is w16_stubs + 4k, and w16_gstub has the slot from the
; return address the call pushed and pops it (SPEC.md 124.19.1). The stub is
; never returned to. There are W16_NBIND of them whatever WIN16 exports: what
; a program imports is what it binds. Four bytes rather than `mov ax, k /
; jmp near w16_gate`'s six: 768 image bytes on both arms
w16_stubs:
    ; STKBALANCE-OK: each stub is a call that never returns, entered by the
    ; program's far call - the gate's frame, not a routine of its own
%rep W16_NBIND
    call w16_gstub
    nop                             ; (never run: w16_gstub pops the return)
%endrep
%if ($ - w16_stubs) != W16_NBIND * W16_STUBSZ
  %error "w16_stubs: every stub must be W16_STUBSZ bytes"
%endif

; w16_missed - an import WIN16 does not provide, called (SPEC.md 124.12): its
; slot's part is W16B_MISS and the gate has banked the name's slot in
; [w16_missi]. It ends as AH=4Ch ends it, but WIN16's window stays, back to
; its own two lines, naming the call (w16_endshow): a toast would go with the
; window that raised it (SPEC.md 59).
w16_missed:
    push si
    push di
    mov si, w16_r_needs
    mov di, w16_l1
    call w16_strcpy
    push di
    mov bx, [w16_missi]
    call w16_mslot                  ; DI -> its name
    mov si, di
    pop di
    call w16_strcpy
    mov si, w16_r_notyet
    mov di, w16_l2
    call w16_strcpy
    mov byte [w16_endmsg], 1
    mov byte [w16_state], W16S_ENDED
    pop di
    pop si
    ret

w16_r_needs:   db 'Needs ', 0
w16_r_notyet:  db 'which WIN16 does not provide yet.', 0

; =============================================================================
; KERNEL
; =============================================================================

; InitTask (KERNEL.91), Wine's InitTask16: the INSTANCEDATA at DGROUP:0, then
; AX = 1, BX = the command line in the PSP, CX = the stack limit, DX =
; nCmdShow, SI = hPrevInstance, DI = hInstance, ES = the PSP, and a zero
; pushed. The local heap (LocalInit) arrives with LocalAlloc, in S3.
INST_STACKTOP equ 0x0A
INST_STACKMIN equ 0x0C
INST_STACKBOT equ 0x0E

w16k_inittask:
    push es
    mov ax, [w16_psp_]              ; the program's SP once this returns
    add ax, W16F_ARGS - 2
    mov es, [w16_dgroup]
    mov [es:INST_STACKMIN], ax
    mov [es:INST_STACKBOT], ax
    sub ax, [w16_rbx]               ; BX = the stack size, on the way in
    jnb .top
    xor ax, ax
.top:
    add ax, 150
    mov [es:INST_STACKTOP], ax
    pop es
    mov [w16_rcx], ax
    mov word [w16_rbx], 0x81        ; the command tail's text, NUL-ended
                                    ;   (Wine's InitTask16; 124.28.5)
    mov ax, [w16_dgroup]
    mov [w16_rdi], ax
    mov word [w16_rsi], 0
    W16PSP
    mov [w16_res], ax
    or byte [w16_rflags], W16R_SIDI
    mov dx, [w16_dgsize]            ; the local heap: after the stack, to
    or dx, dx                       ;   DGROUP's end - ne_heap bytes, or the
    jnz .dgend                      ;   rest of 64KB (SPEC.md 124.9)
    mov dx, 0xFFFC
.dgend:
    mov bx, [w16_lbase]
    cmp bx, dx
    jae .noheap
    cmp word [w16_heap], 0
    je .noheap
    mov ax, [w16_dgroup]
    call w16_linit
.noheap:
    mov ax, 1
    mov dx, 1                       ; nCmdShow: SW_SHOWNORMAL, or what
    xor dl, [w16_show]              ;   WinExec was given (124.28.5)
    ret

; lstrlen (KERNEL.90) - args: +0 lpString
w16k_lstrlen:
    call w16_args
    les bx, [es:bx]
    xor ax, ax
.c:
    cmp byte [es:bx], 0
    je .out
    inc ax
    inc bx
    jmp short .c
.out:
    ret

; WaitEvent (KERNEL.30): no events are ever posted to a task here
w16k_waitevent:
    xor ax, ax
    ret

; --- profiles: w16prof.inc (SPEC.md 124.14). The default's copy stays here
; ------------------------------------------------------------------------------

; w16_profdef - ES:BX = GetProfileString's arguments: copy the default
w16_profdef:
    push si
    push di
    push ds
    mov cx, [es:bx]
    xor ax, ax
    jcxz .out
    dec cx
    mov si, [es:bx + 6]
    mov dx, [es:bx + 8]
    les di, [es:bx + 2]
    or dx, dx                       ; a NULL default leaves the buffer as it
    jz .out                         ;   was and answers 0, as Windows 3.0 did
    mov ds, dx
.c:
    jcxz .end
    mov dl, [si]
    or dl, dl
    jz .end
    mov [es:di], dl
    inc si
    inc di
    inc ax
    dec cx
    jmp short .c
.end:
    mov byte [es:di], 0
.out:
    pop ds
    pop di
    pop si
    ret

; lstrcpy (KERNEL.88) - args: +0 lpSrc, +4 lpDst. DX:AX = lpDst
w16k_lstrcpy:
    call w16_args
    xor cx, cx
    jmp short w16_lstr
; lstrcat (KERNEL.89) - args: as lstrcpy, the copy at lpDst's end
w16k_lstrcat:
    call w16_args
    mov cx, 1
    ; fall into w16_lstr
w16_lstr:
    push si
    push di
    push ds
    mov ax, [es:bx + 4]
    mov dx, [es:bx + 6]
    push ax
    push dx
    lds si, [es:bx]
    les di, [es:bx + 4]
    jcxz .copy
.end:
    cmp byte [es:di], 0
    je .copy
    inc di
    jmp short .end
.copy:
    lodsb
    stosb
    or al, al
    jnz .copy
    pop dx
    pop ax
    pop ds
    pop di
    pop si
    ret

; WinHelp (USER.171) - +0 dwData, +4 wCommand, +6 lpHelpFile, +10 hWnd.
; Windows' WINHELP.EXE, started as a task of this instance and sent the
; request (SPEC.md 124.28.10, w16t_help) - the arguments become SendMessage's.
; When it cannot be started, a message box says so - the arguments are
; rewritten in place as MessageBox's, which are as many bytes - and TRUE is
; the answer, so the program does not add a message of its own
w16u_winhelp:
    call w16_args
    TCALL w16t_help
    jc .say
    cmp ax, 0xFFFF
    jne .ret
    jmp w16u_sendmsg
.ret:
    ret
.say:
    LJMP w16n_nohelp                ; the library part's: a refusal is rare

; w16_asmsgbox - ES:BX = twelve bytes of arguments whose +10 is an hWnd:
; rewritten as MessageBox(hWnd, w16pf_ins + 128, w16pf_ins, MB_OK |
; MB_ICONINFORMATION) and run as that import
w16_asmsgbox:
    mov word [es:bx], 0x0040
    mov word [es:bx + 2], w16pf_ins
    mov [es:bx + 4], ds
    mov word [es:bx + 6], w16pf_ins + 128
    mov [es:bx + 8], ds
    jmp w16u_msgbox

w16_s_nohelp1:  db 'Help is not available.', 13, 10, 'WINHELP.EXE could not be started, so ', 0
w16_s_itshelp:  db 'its help', 0
w16_s_nohelp2:  db ' cannot be opened.', 0

section .w16dlg                     ; ShellAbout and WinHelp's refusal: the
                                    ;   library part's, being rare

; ShellAbout (SHELL.22) - +0 hIcon, +2 lpszOtherStuff, +6 lpszApp, +10 hWnd.
; A WIN16 message box (SPEC.md 124.15.3): "About" and the application, then
; the application (after a '#' when there is one), the other line, and what
; it is running on
W16LIB w16sh_about
    push si
    push di
    ICALL w16_args
    mov di, w16pf_ins               ; the caption: "About " + the title part
    mov si, w16_s_about
    ICALL w16_strcpy
    push es
    les si, [es:bx + 6]
    mov ax, es
    or ax, si
    jz .noapp
    mov cx, 40
    mov dl, '#'
    ICALL w16_fcopyn                 ; up to a '#'
    mov byte [di], 0
    mov di, w16pf_ins + 128         ; the text: after the '#', else the same
    cmp byte [es:si], '#'
    jne .whole
    inc si
    jmp short .line1
.whole:
    pop es
    push es
    les si, [es:bx + 6]
.line1:
    mov cx, 60
    xor dl, dl
    ICALL w16_fcopyn
    jmp short .other
.noapp:
    mov byte [di], 0
    mov di, w16pf_ins + 128
.other:
    pop es
    push es
    mov word [di], 0x0A0D
    add di, 2
    les si, [es:bx + 2]
    mov ax, es
    or ax, si
    jz .us
    mov cx, 120
    xor dl, dl
    ICALL w16_fcopyn
    mov word [di], 0x0A0D
    add di, 2
.us:
    pop es
    mov si, w16_s_on8088
    ICALL w16_strcpy
    pop di
    pop si
    ICALL w16_asmsgbox
    ret

; w16n_nohelp - WinHelp's refusal (w16u_winhelp), ES:BX = its arguments:
; "Help is not available", rewritten as MessageBox's and run as that import
w16n_nohelp:
    push si
    push di
    mov di, w16pf_ins + 128
    mov si, w16_s_nohelp1
    ICALL w16_strcpy
    push es
    les si, [es:bx + 6]             ; the file's last component
    mov ax, es
    or ax, si
    jz .noname
    call w16_lastpart               ; ES:SI -> it
    ICALL w16_fcopy40
    jmp short .named
.noname:
    pop es
    push es
    push ds
    pop es
    mov si, w16_s_itshelp
    ICALL w16_strcpy
.named:
    pop es
    mov si, w16_s_nohelp2
    ICALL w16_strcpy
    mov word [w16pf_ins], 'He'      ; the caption: "Help"
    mov word [w16pf_ins + 2], 'lp'
    mov byte [w16pf_ins + 4], 0
    pop di
    pop si
    ICALL w16_asmsgbox
    ret

; w16_lastpart - ES:SI a far path -> ES:SI past its last '\', '/' or ':'
w16_lastpart:
    push di
    mov di, si
.c:
    mov al, [es:di]
    or al, al
    jz .out
    inc di
    cmp al, '\'
    je .cut
    cmp al, '/'
    je .cut
    cmp al, ':'
    jne .c
.cut:
    mov si, di
    jmp short .c
.out:
    pop di
    ret

section .text

w16_s_about:    db 'About ', 0
w16_s_on8088:   db 13, 10, 'WIN16 on os8088', 13, 10
                db 'Contributed by Jorge Gonzalez', 0

; w16_fcopyn - ES:SI a far string -> DS:DI, at most CX characters, stopping
; at its NUL or at DL (0 = none). DI and SI end past what was copied; no NUL
; is written. Keeps the rest but AL.
w16_fcopyn:
    jcxz .out
.c:
    mov al, [es:si]
    or al, al
    jz .out
    or dl, dl
    jz .put
    cmp al, dl
    je .out
.put:
    mov [di], al
    inc si
    inc di
    loop .c
.out:
    ret

; w16_fcopy40 - ES:SI -> DS:DI, at most 40 characters, NUL-terminated
w16_fcopy40:
    push cx
    push dx
    mov cx, 40
    xor dl, dl
    call w16_fcopyn
    mov byte [di], 0
    pop dx
    pop cx
    ret

; --- the program ends itself (SPEC.md 124.15.3) -----------------------------

; FatalAppExit (KERNEL.137) - +0 lpMessage, +4 wAction: the program ends,
; its window showing the message
w16k_fatalapp:
    push si
    push di
    call w16_args
    mov di, w16_l1
    les si, [es:bx]
    mov ax, es
    or ax, si
    jz .nomsg
    call w16_fcopy40
.nomsg:
    mov si, w16_s_fatalapp
    jmp short w16_endself

; FatalExit (KERNEL.1) - +0 the code
w16k_fatalexit:
    push si
    push di
    call w16_args
    mov ax, [es:bx]
    mov di, w16_l1
    mov si, w16_s_fatalx
    call w16_strcpy
    call w16_putdec
    mov word [di], ')'
    mov si, w16_s_empty
    ; fall into w16_endself

; w16_endself - SI = the second line: the program is over, as w16_missed
; ends one. Pops the DI and SI its callers pushed
w16_endself:
    mov di, w16_l2
    call w16_strcpy
    mov byte [w16_endmsg], 1
    mov byte [w16_state], W16S_ENDED
    pop di
    pop si
    ret

w16_s_fatalapp: db 'It ended itself (FatalAppExit).', 0
w16_s_fatalx:   db 'It ended itself (FatalExit ', 0

; OutputDebugString (KERNEL.115): nowhere to go
w16k_debugstr:
    ret

; DOS3Call (KERNEL.102): bound by the loader straight to this, not to a gate
; stub, so it is int 21h with the program's own registers and flags back
w16k_dos3call:
    ; STKBALANCE-OK: a far call's target, left by retf
    int 0x21
    retf

; =============================================================================
; USER: the window calls WinMine 3.10 makes at start-up (SPEC.md 124.15.3)
; =============================================================================

; GetDesktopWindow (USER.286)
w16u_desktop:
    mov ax, W16_HDESK
    ret

; GetLastActivePopup (USER.287) - +0 hWnd: the window itself
w16u_lastpopup:
    call w16_args
    mov ax, [es:bx]
    ret

; IsIconic (USER.31), IsZoomed (USER.272) - +0 hWnd: a child's WS_MINIMIZE
; or WS_MAXIMIZE, an MDI child's (SPEC.md 124.27.5). A top-level window is
; os8088's, which minimizes and maximizes none: 0
w16u_iszoomed:
    mov dx, WS_MAXIMIZE_HI
    jmp short w16u_isstyle
w16u_isiconic:
    mov dx, WS_MINIMIZE_HI
w16u_isstyle:
    call w16_args
    mov ax, [es:bx]
    call w16_hwnd2rec
    mov ax, 0
    jc .out
    test word [bx + W16W_STYLE + 2], WS_CHILD_HI
    jz .out
    test [bx + W16W_STYLE + 2], dx
    jz .out
    inc ax
.out:
    ret

; BringWindowToTop (USER.45) - +0 hWnd
w16u_totop:
    call w16_args
    mov ax, [es:bx]
    call w16_hwnd2rec
    jc .no
    call w16_frontwnd
    mov ax, 1
    ret
.no:
    xor ax, ax
    ret

; FindWindow (USER.50) - +0 lpWindowName, +4 lpClassName: the program's own
; top-level window whose class and text match, case blind; NULL matches all
w16u_findwnd:
    push si
    push di
    call w16_args
    mov ax, [es:bx + 4]
    mov dx, [es:bx + 6]
    mov byte [w16_fwcls], 0
    mov cx, ax
    or cx, dx
    jz .title
    call w16_farname                ; [w16_namebuf]
    jc .none
    mov byte [w16_fwcls], 1
.title:
    les si, [es:bx]
    mov [w16_fwt], si
    mov [w16_fwt + 2], es
    xor cx, cx
.slot:
    cmp cx, W16_MAXWND
    jae .none
    call w16_slot2rec
    test byte [bx + W16W_FLAGS], W16WF_USED
    jz .next
    test byte [bx + W16W_FLAGS], W16WF_DYING
    jnz .next
    test word [bx + W16W_STYLE + 2], WS_CHILD_HI
    jnz .next
    cmp byte [w16_fwcls], 0
    je .ct
    cmp byte [bx + W16W_KIND], W16Q_PROG
    jne .next
    push cx
    mov al, [bx + W16W_CLS]
    call w16_clsget
    mov di, ax
    mov si, w16_namebuf
    mov cx, 16
    push es
    push ds
    pop es
    cld
    repe cmpsb
    pop es
    pop cx
    jne .next
.ct:
    mov ax, [w16_fwt]
    or ax, [w16_fwt + 2]
    jz .hit
    call w16_fwcmp
    jne .next
.hit:
    call w16_rec2hwnd
    jmp short .out
.next:
    inc cx
    jmp short .slot
.none:
    xor ax, ax
.out:
    pop di
    pop si
    ret

; SetClassWord (USER.130) - +0 wNewWord, +2 nIndex, +4 hWnd. The class's
; background brush (and every window of the class's, which each keep a copy)
; or style; anything else - the icon, the cursor - is kept nowhere: 0
GCW_HBRBACKGROUND equ -10
GCW_STYLE         equ -26

w16u_setclsword:
    push si
    call w16_args
    mov dx, [es:bx]
    mov cx, [es:bx + 2]
    mov ax, [es:bx + 4]
    call w16_hwnd2rec
    jc .no
    mov al, [bx + W16W_CLS]         ; the program's classes (124.25.18)
    cmp al, 0xFF
    je .no
    call w16_clsget
    mov si, ax
    cmp cx, GCW_STYLE
    je .style
    cmp cx, GCW_HBRBACKGROUND
    jne .no
    mov ax, dx
    xchg ax, [si + W16C_HBR]
    call w16_clsput
    push ax
    mov al, [bx + W16W_CLS]
    xor cx, cx
.w:
    cmp cx, W16_MAXWND
    jae .wd
    call w16_slot2rec
    test byte [bx + W16W_FLAGS], W16WF_USED
    jz .wn
    cmp [bx + W16W_CLS], al         ; (only a class's own windows have it)
    jne .wn
    mov [bx + W16W_HBR], dx
.wn:
    inc cx
    jmp short .w
.wd:
    pop ax
    jmp short .out
.style:
    mov ax, dx
    xchg ax, [si + W16C_STYLE]
    call w16_clsput
    jmp short .out
.no:
    xor ax, ax
.out:
    pop si
    ret

; w16_fwcmp - BX = a window: ZF=1 its text equals [w16_fwt]'s, case blind.
; Keeps BX and CX.
w16_fwcmp:
    push cx
    push si
    push di
    push es
    mov dx, ds
    mov di, w16pf_ins
    mov cx, 128
    call w16_gettext
    mov si, w16pf_ins
    les di, [w16_fwt]
.c:
    mov al, [si]
    mov ah, [es:di]
    cmp al, 'a'
    jb .u1
    cmp al, 'z'
    ja .u1
    sub al, 'a' - 'A'
.u1:
    cmp ah, 'a'
    jb .u2
    cmp ah, 'z'
    ja .u2
    sub ah, 'a' - 'A'
.u2:
    cmp al, ah
    jne .out
    or al, al
    jz .out
    inc si
    inc di
    jmp short .c
.out:
    pop es
    pop di
    pop si
    pop cx
    ret

; GetVersion (KERNEL.3): Windows 3.10 in AX (AL = major), DOS 3.30 in DX -
; the same DOS int 21h AH=30h answers
w16k_getversion:
    mov ax, 0x0A03
    mov dx, 0x031E
    ret

; GetWinFlags (KERNEL.132): real mode, so never WF_PMODE; the CPU class the
; loader measured, and the coprocessor when there is one. The kern_mega arm is
; standard mode's: WF_PMODE | WF_STANDARD and the 286 or 386 bit (124.31.6)
WF_PMODE  equ 0x0001
WF_CPU286 equ 0x0002
WF_CPU386 equ 0x0004
WF_STANDARD equ 0x0010
WF_CPU086 equ 0x0040
WF_CPU186 equ 0x0080
WF_80x87  equ 0x0400

w16k_getwinflags:
    call OSAPI_CPU_INFO             ; AL = the tier, AH = CPU_F_*
%ifdef W16_X87_EMU                  ; (the test build's machine has none:
    and ah, ~CPU_F_X87              ;   the runtime takes its no-8087 path)
%endif
%ifdef PKG_MEGA
    mov dx, WF_PMODE | WF_STANDARD | WF_CPU286  ; (SPEC.md 124.31.6)
    cmp al, CPU_286
    jbe .fpu
    mov dx, WF_PMODE | WF_STANDARD | WF_CPU386
    jmp short .fpu
%endif
    mov dx, WF_CPU286
    cmp al, CPU_8086
    jne .fpu
    mov dx, WF_CPU186
    cmp byte [w16_cpu186], 0
    jne .fpu
    mov dx, WF_CPU086
.fpu:
    test ah, CPU_F_X87
    jz .out
    or dx, WF_80x87
.out:
    mov ax, dx
    xor dx, dx
    ret

; IsDBCSLeadByte (KERNEL.207): no double-byte character sets here
w16k_isdbcs:
    xor ax, ax
    ret

; GetModuleFileName (KERNEL.49): "A:\DIR\NAME.EXE", the program's folder
; from the root (OSAPI_FILE_PATH), truncated to the buffer; on a library's
; handle the folder the library was found in (SPEC.md 124.23.1.1), as its
; module block keeps it. A setup takes its own files from that folder:
; _MSTEST's from a temporary one. The instance is put back where it stood.
; The library part's (SPEC.md 124.19): a program asks once or twice, at its
; start. args: +0 nSize, +2 lpBuffer (off, seg), +6 hModule
section .w16dlg
W16LIB w16k_getmodfn
    push si
    push di
    call OSAPI_FILE_HERE            ; where the instance stands, put back
    push dx
    push bx
    ICALL w16_args
    mov ax, [es:bx + 6]             ; hModule: a library's (SPEC.md 124.23.5)
    ICALL w16_libof                 ; SI -> its record
    mov dx, [w16_dir]               ; ...or the program's
    mov al, [w16_vol]
    mov di, w16_name
    jc .who
    lea di, [si + W16L_FILE]
    W16SEG es, [si + W16L_MREC]     ; its own folder and volume (124.26.11)
    mov dx, [es:W16LM_DIR]
    mov al, [es:W16LM_VOL]
.who:
    push di                         ; the name
    push ax                         ; AL = the volume
    push dx                         ; the folder
    ICALL w16_args
    mov cx, [es:bx]                 ; nSize
    les di, [es:bx + 2]
    mov [w16_scratch + 2], di       ; where the name starts, for the length
    pop dx
    pop bx                          ; BL = the volume
    xor ax, ax
    jcxz .none
    dec cx                          ; room for the NUL
    mov al, bl
    add al, 'A'
    call .put
    mov al, ':'
    call .put
    push cx                         ; the folder (SPEC.md 124.23.5): from
    push di                         ;   the root, "\" at the root itself
    call OSAPI_FILE_GOTO_QM         ;   (CX and DI the driver's on a
    pop di                          ;   redirected volume)
    pop cx
    push cx
    inc cx                          ; (its NUL takes the room kept for ours)
    push ds                         ; an X cell: the buffer is the caller's
    push es                         ;   DS's, so the program's segment is ours
    pop ds                          ;   for the call
    call OSAPI_FILE_PATH            ; CX = its length; refused, too long:
    pop ds
    pop ax                          ;   none
    jnc .path
    xor cx, cx
.path:
    add di, cx
    sub ax, cx
    xchg ax, cx                     ; the room left
    cmp byte [es:di - 1], '\'
    je .sep
    mov al, '\'
    call .put
.sep:
    pop si                          ; the name
.name:
    lodsb
    or al, al
    jz .end
    call .put
    jmp short .name
.end:
    mov byte [es:di], 0
    mov ax, di
    sub ax, [w16_scratch + 2]
    jmp short .back
.none:
    pop si
.back:
    pop bx                          ; the instance where it stood
    pop dx
    push ax
    call OSAPI_FILE_GOTO_QM
    pop ax
    pop di
    pop si
    ret
.put:                               ; AL -> ES:DI if CX allows
    jcxz .full
    mov [es:di], al
    inc di
    dec cx
.full:
    ret
section .text

; =============================================================================
; A program's own libraries, as the image reaches them (SPEC.md 124.23): both
; the loader part and the library part call these
; =============================================================================

; w16_libfind - a library already loaded by the file name in [w16_lname], or
; by the module name its stem is: its count raised, AL = its record. CF=1
; none. Keeps the rest.
w16_libfind:
    push bx
    push cx
    push si
    push di
    mov si, w16_libs
    xor bx, bx
.rec:
    cmp byte [si + W16L_COUNT], 0
    je .next
    push si                         ; the file name, whole
    lea di, [si + W16L_FILE]
    mov si, w16_lname
.f:
    mov al, [si]
    cmp al, [di]
    jne .fne
    inc si
    inc di
    or al, al
    jnz .f
    pop si
    jmp short .hit
.fne:
    pop si
    mov di, w16_lname               ; ...or its stem, the module's name
    xor cx, cx
.m:
    mov al, [di]
    or al, al
    jz .mend
    cmp al, '.'
    je .mend
    cmp cx, 8
    jae .next
    push bx
    mov bx, cx
    cmp al, [si + bx + W16L_NAME]
    pop bx
    jne .next
    inc di
    inc cx
    jmp short .m
.mend:
    jcxz .next
    cmp cx, 8
    jae .hit
    push bx
    mov bx, cx
    cmp byte [si + bx + W16L_NAME], 0
    pop bx
    jne .next
.hit:
    inc byte [si + W16L_COUNT]
    mov al, bl
    clc
    jmp short .out
.next:
    add si, W16L_SIZE
    inc bx
    cmp bx, W16_NLIB
    jb .rec
    stc
.out:
    pop di
    pop si
    pop cx
    pop bx
    ret

; w16_libof - AX = a handle: SI -> the library's record and BX = its index
; if it is one (its hInstance, or its module block). CF=1 not. Keeps AX.
w16_libof:
    or ax, ax
    jz .no
    mov si, w16_libs
    xor bx, bx
.r:
    cmp byte [si + W16L_COUNT], 0
    je .n
    cmp ax, [si + W16L_HINST]
    je .yes
    cmp ax, [si + W16L_MREC]
    je .yes
.n:
    add si, W16L_SIZE
    inc bx
    cmp bx, W16_NLIB
    jb .r
.no:
    stc
    ret
.yes:
    clc
    ret

; w16_libproc - an export of library BL (SPEC.md 124.23.3): by name (ES:DI,
; CL characters, case aside: the resident names, then the non-resident) or
; by ordinal (CL = 0, AX). out: DX:AX = its address, its thunk's when it is
; in a discardable segment (124.26.11); CF=1 it has none. Keeps the rest.
w16_libproc:
    push bx
    push cx
    push si
    push di
    push bp
    push ds
    xor bh, bh
    mov si, bx
    mov bx, 5
.x32:
    shl si, 1
    dec bx
    jnz .x32
    W16SEG ds, [si + w16_libs + W16L_MREC] ; DS = the module block from here
    or cl, cl
    jz .ord
    mov si, [W16LM_RES]
    call .find
    jnc .ord
    cmp word [W16LM_NRESN], 0
    je .none
    mov si, [W16LM_NRES]
    call .find
    jc .none
.ord:                               ; AX = the ordinal: w16_entrypt's walk
    mov si, [W16LM_ENT]
    mov bx, ax
    mov cx, 1
.bundle:
    xor ax, ax
    mov al, [si]
    or al, al
    jz .none
    mov dl, [si + 1]
    add si, 2
    or dl, dl
    jnz .live
    add cx, ax
    jmp short .bundle
.live:
    mov di, 3
    cmp dl, 0xFF
    jne .size
    mov di, 6
.size:
    mov bp, bx
    sub bp, cx
    jb .none
    cmp bp, ax
    jb .here
    add cx, ax
    push dx
    mul di
    pop dx
    add si, ax
    jmp short .bundle
.here:
    mov ax, bp
    push dx
    mul di
    pop dx
    add si, ax
    cmp dl, 0xFF
    je .mov
    cmp dl, 0xFE
    je .none                        ; a constant names no code
    mov ax, [si + 1]
    jmp short .got
.mov:
    mov dl, [si + 3]
    mov ax, [si + 4]
.got:
    xor dh, dh
    or dx, dx
    jz .none
    cmp dx, [W16LM_NSEG]
    ja .none
    mov bp, bx                      ; BP = the ordinal
    mov bx, dx
    dec bx
    shl bx, 1
    mov dx, [W16LM_SEGS + bx]
    or dx, dx                       ; 0: discardable, reached through its
    jnz .seg                        ;   thunk (SPEC.md 124.26.11)
    mov dx, [W16LM_TCS]
    or dx, dx
    jz .none
    lea ax, [bp - 1]
    mov cl, 3                       ; * W16TK_SIZE
    shl ax, cl
.seg:
    clc
    jmp short .out
.none:
    xor ax, ax
    xor dx, dx
    stc
.out:
    pop ds
    pop bp
    pop di
    pop si
    pop cx
    pop bx
    ret
; .find - DS:SI = a names table (its first entry the module's own, skipped),
; ES:DI the name, CL its length: AX = its ordinal, CF=1 not there
.find:
    lodsb
    xor ah, ah
    or al, al
    jz .nf
    add si, ax
    inc si
    inc si
.e:
    mov al, [si]
    or al, al
    jz .nf
    cmp al, cl
    jne .sk
    push cx
    push si
    push di
    xor ch, ch
.c:
    inc si
    mov al, [si]
    mov ah, [es:di]
    cmp al, 'a'
    jb .u1
    cmp al, 'z'
    ja .u1
    sub al, 0x20
.u1:
    cmp ah, 'a'
    jb .u2
    cmp ah, 'z'
    ja .u2
    sub ah, 0x20
.u2:
    cmp al, ah
    jne .ne
    inc di
    loop .c
    pop di
    pop si
    pop cx
    mov al, [si]
    xor ah, ah
    add si, ax
    mov ax, [si + 1]
    clc
    ret
.ne:
    pop di
    pop si
    pop cx
.sk:
    mov al, [si]
    xor ah, ah
    add si, ax
    add si, 3
    jmp short .e
.nf:
    stc
    ret

; w16_lmtramp - where a call into a library's LibMain enters (SPEC.md
; 124.23.4): w16_cbenter leaves AX = DS = the program's DGROUP, and this
; gives the library Windows' registers instead
w16_lmtramp:
    mov di, [cs:w16_lmdi]
    mov cx, [cs:w16_lmcx]
    mov si, [cs:w16_lmsi]
    mov es, [cs:w16_lmes]
    mov ds, [cs:w16_lmds]
    jmp far [cs:w16_lmfar]

; w16_ldlibin - [w16_lname] loaded while the program runs (LoadLibrary,
; SPEC.md 124.23.5): in the loader part, as w16_ldin loads (w16_ldcall).
; out: CF=0 AL = the record or 0FFh no such file; CF=1 refused. Clobbers AX
w16_ldlibin:
    push bx
    mov bx, w16l_rtlib              ; XSEC-OK: part 5's, w16_ldcall calls it there
    call w16_ldcall
    pop bx
    ret

; =============================================================================
; USER
; =============================================================================

; InitApp (USER.5): the message queue exists from the start here
w16u_initapp:
    mov ax, 1
    ret

; =============================================================================
; KEYBOARD
; =============================================================================

; GetKBCodePage (KEYBOARD.132): the IBM PC's own
w16kb_codepage:
    mov ax, 437
    ret

w16_s_error: db 'Error', 0
w16_s_empty: db 0
