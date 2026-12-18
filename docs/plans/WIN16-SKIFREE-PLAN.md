# SkiFree under WIN16 (both arms)

Status: **open** (one item below). Contract: SPEC.md §124.35.

SkiFree 1.0 (Chris Pirih, Microsoft, 1991) is a Windows 3.0 game: one
88,848-byte `SKI.EXE`, a two-segment 8086 program (code 23,094 bytes, DGROUP
3,016) with 65 imports, 86 4-bit DIB bitmaps, 6 icons, two string tables and
no menu. It runs in real mode, so both of WIN16's arms run it: `kern_big`,
compared with Windows 3.0 `win /r`, and `kern_mega`, compared with Windows
3.1 `win /s`. No SkiFree file is in this repository. Testing needs the user's
own copy.

## Census

`tools/w16reach.py`: `SKI.EXE 88848 3.00 8086 imp 65 miss 0 seg 2 dis 1 R2`.
R2 only says the file is over 64 KB; WIN16 loads it on both arms. No import
is missing. What it leans on:

- one frame of class style `CS_OWNDC | CS_HREDRAW | CS_VREDRAW |
  CS_BYTEALIGNWINDOW`, window style `WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN`,
  and a `WS_CHILD` status window it places with `MoveWindow` flush with the
  client's right edge;
- the status window's text in `GetStockObject(OEM_FIXED_FONT)`, measured by
  `GetTextMetrics` (`tmHeight` is its line pitch) and `GetTextExtent`;
- a `PeekMessage` loop that steps the game at most every 40 ms by
  `GetTickCount`, and draws every frame through its own DC with `BitBlt`,
  `PatBlt` and `SetDIBitsToDevice`;
- `FindWindow` for a single instance, and `int 21h` directly.

## Walls (2026-12-17)

On main (90d87a5cb) SkiFree started and played on both arms. Two things
differed from Windows 3.1:

| Wall | Seen | Cause | Fix | SPEC |
|---|---|---|---|---|
| 1 | During play the status window lost its frame and labels; only the figures stayed. | Each frame's blits over the parent drew across the child. A child that spans no side of the client is not in WIN16's one-rectangle DC clip, so `WS_CLIPCHILDREN` did not protect it. | A drawing call (`W16B_DRAW` in its bind slot, 26 calls) on a DC of a `WS_CLIPCHILDREN` window with a visible child runs once a band around the child (`w16s_holes`, part 9). The parent's paint invalidates its children whatever its style (`w16_pkids`). | 124.35.1 |
| 2 | The status text was in the proportional System font, 16 pixels a line. | `OEM_FIXED_FONT` answered the System font. | A fifth face, Terminal (`W16_HFTRM`), 8 x 12 on VGA and 8 x 8 on EGA, Hercules and CGA, drafted from Wine's Fixedsys (LGPL). `tmCharSet` 255. `CreateFont` maps the name "Terminal". | 124.35.2 |

`W16B_DRAW` is 40h in the slot's argument-byte count. Bit 7 was taken:
InitTask's count is -2 (FEh). The first build used 80h, masked InitTask's
count to 7Eh, and SkiFree stopped at its own "Assertion Failed" before its
first frame. `w16_argb` now takes the flag off only when bit 7 is clear.

### Rows

| Row | Fixture | On main | On this branch | On Windows 3.1 |
|---|---|---|---|---|
| `win16skihole` | `tests/win16/skihole.c`: two `WS_CLIPCHILDREN` windows in turn, own DC and shared DC, each drawn over through `GetDC` | FAIL: 2,889 of 3,744 pixels inside each child dark | PASS: 0 dark | both children white, text and line cut at them |
| `win16skioem` | `tests/win16/skioem.c`: `OEM_FIXED_FONT`'s metrics in the title | FAIL: `16 7 0 33 64 System` | PASS: `12 8 255 48 64 Terminal` | `12 8 255 48 64 Terminal` |

### Cost

| | main | this branch | change |
|---|---|---|---|
| real mode image + bss | 37,047 + 27,581 = 64,628 | 37,070 + 27,583 = 64,653 | +25 (371 of 65,024 left) |
| kern_mega image + bss | 39,236 + 25,743 = 64,979 | 39,259 + 25,745 = 65,004 | +25 (20 left) |
| part 3 (library), real / mega | 63,921 / 64,661 | 63,945 / 64,685 | +24: the dispatch gate and `w16_argb` |
| part 9 (system), real / mega | 24,021 / 45,610 | 24,573 / 46,162 | +552: `w16s_holes`, the Terminal name |
| font part, VGA `sys16` / `sys12` / `sys08` | 7,059 / 5,702 / 4,600 | 8,534 / 6,778 / 5,690 | +1,475 / +1,076 / +1,090: the Terminal face |

A call that does not draw, or draws on a window that is not
`WS_CLIPCHILDREN`, pays one byte read, an `and`, a `cmp` and a taken branch.
A drawing call on a `WS_CLIPCHILDREN` window with a visible interior child
runs up to four times, each clipped to one band.

## QA (2026-12-17, QEMU, VGA)

| Flow | kern_mega | kern_big | Windows 3.1 / 3.0 |
|---|---|---|---|
| Starts from autostart; title screen, signs and status window | yes | yes | same |
| Status window: 4 lines of Terminal, 140 x 52, flush right | yes | yes | same |
| Ski with the numeric keypad; trees, rocks, jumps, crash | yes | yes | same |
| Status window keeps frame and labels during play | yes (was not on main) | yes | same |
| `Dist` after three `2` presses and 6 s | 994 m | 906 m | 902 m (3.1) |
| F2 restarts to the title screen | yes | yes | same |
| F3 pauses (title "Ski Paused ... Press F3 to continue"), F3 resumes | yes | yes | same |
| Alt+F4 exits to the desktop | yes | yes | same |

## Open

- **The skier rides higher at speed.** At rest he stands at a third of the
  client's height, as on Windows. SkiFree's step per frame is its speed
  times the frame interval, and the view leads the skier by a step, so the
  longer WIN16's frame, the higher he rides: at 27 m/s he reaches the top
  edge where Windows 3.1 keeps him 58 pixels above his resting place. That
  is WIN16's redraw speed under QEMU (owner: WIN16, the paint path), not
  its logic. Not measured on MartyPC.
- **Fixedsys.** `SYSTEM_FIXED_FONT` (16) is still the System font; Windows
  3.1's is Fixedsys, 8 x 15 on VGA (124.35.2).
- **EGA and CGA.** Terminal's 8 x 8 face (`trm08`) is built and selected on
  those adapters, but SkiFree was compared on VGA only.
