# Amstrad PC1512 / PC1640 mouse — delivery plan

Status: planned. Nothing below is implemented or tested.

## Goal

The mouse that plugs into an Amstrad PC1512 or PC1640 drives the os8088
pointer, clicks and drags. It is not a serial mouse, so no existing path sees
it.

## The hardware, as documented

| Part | Behaviour | Source |
|---|---|---|
| X / Y movement | 8-bit counters, ports `78h` / `7Ah`. A write of any value clears one | [TR 1] |
| Sign | Right and up count positive | [TR 1] |
| Scale | 8 counts per mm | [TR 1] |
| Motion interrupt | None; polled | [TR 1] |
| Buttons | Keyboard bytes: left `7Eh`, right `7Dh`; release `FEh` / `FDh` | [TR 2], [86Box] |
| ROM on a button | INT 9 far-calls the INT 6 vector (AL = code); carry set inserts AX as a key | [TR 2] |
| ROM identity | ROS at `FC000h`, Amstrad copyright string at offset 3 | [TR 2] |

[TR 1]: https://www.seasip.info/AmstradXT/1512tech/section1.html
[TR 2]: https://www.seasip.info/AmstradXT/1512tech/section2.html
[86Box]: https://github.com/86Box/86Box/blob/master/src/machine/m_amstrad.c

Open questions, none to be assumed:

- The manual describes a release flag for INT 6 and also says "release codes
  are ignored". The design below does not depend on the answer.
- 86Box's read handler clears a counter on read; the manual says only a write
  clears. Read then write is right under both.
- MAME's Y sign appears to disagree with the manual.
- The ROM string was read for the PC1512. The PC1640's is unconfirmed.
- INT 6's return convention (`retf` with carry) must be read off a real ROM.

## Design

**One driver for both built-in mice.** `PC1MOUSE.DRV` gains an Amstrad
backend, chosen by ROM identity at attach. It does not get a row of its own:
`kern_big`'s 16 `SYSTEM.CFG` driver bits are all taken (bit 11 is still read
as Ethernet's), and one row means no new kernel table, bit, class or disk
file. The two machines cannot be confused with each other, and a PC is at most
one of them.

- File name stays `PC1MOUSE.DRV`, so disks, Setup and the release inventory do
  not change. The row title and `drivers/catalog.toml` text are renamed to
  cover both (proposed: `Onboard Mouse`).
- **Detection before any port access.** CPU is 8086-class, then the PC1 ROM
  words (unchanged), then the Amstrad ROS string. Anything else refuses with
  `DRVE_HW` and touches nothing.
- **Movement.** The existing worker reads both counters, writes to clear them,
  negates Y and calls `OSAPI_MOUSE_FEED`. The divisor is chosen by
  measurement, with a carried remainder.
- **Buttons.** The kernel's key map already records any scan code's make and
  break once armed, so the worker asks `OSAPI_KEY_DOWN` for `7Eh` and `7Dh`,
  as it does for the PC1's codes. No kernel button code.
- **Keeping buttons from typing.** The ROM's INT 6 default can turn a button
  into a keystroke from NVR settings. Attach points INT 6 at a stub that
  returns carry clear; detach restores the saved vector. INT 6 is only touched
  after the Amstrad ROM matched.
- **Resident cost target: zero**, apart from any difference in the title
  string. The image may grow past its one-sector `DRVM_IMG_PC1`.

Not taken: extending the kernel's `77h`–`79h` filter to `7Dh`/`7Eh` (resident
bytes on every machine, and unnecessary if the INT 6 stub works).

Known side effect to check: while the row is loaded the kernel's PC1 filter
also eats `77h`–`79h`, which on an Amstrad are the joystick's fire and right
codes ([TR 2]). Either accept and document this, or make the Amstrad backend's
behaviour explicit in the filter; decide in wave 1 from the measured cost.

**Out of scope:** PC200, PPC512, PC2086 and PC3086 (86Box suggests some share
the ports; none is checked), the Amstrad joystick, NVR button settings, and
Amstrad video modes. A serial mouse on COM1/2 is unaffected.

**Kernels.** `kern_big` and `kern_emu` ship the row; `kern_mega` is for 286+
and the CPU check refuses. `kern_small` has no driver layer.

## Stories

### Wave 0 — ground truth (no shipped change)

- [ ] 86Box (this host has `pc1512` and `pc1640` ROM directories) boots the current system disk. Record
  adapter, picture and keyboard behaviour. A boot failure is its own work and
  stops this plan.
- [ ] From the ROM images: the identity string and its address on both
  machines, and what INT 9 does with `7Eh`/`7Dh` and releases, including how
  it calls and returns from INT 6.

### Wave 1 — contract and driver

- [ ] SPEC §9.15 covers both mice: detection, ports, signs, button path, INT 6
  ownership, the joystick-code decision.
- [ ] Detection and attach: an Amstrad attaches; a PC1 behaves as before; any
  other machine refuses with no port or vector touched.
- [ ] Movement: the pointer follows both axes in the correct direction.
- [ ] Buttons: left and right click, drag and release work; no stray
  keystrokes; typing is unaffected.
- [ ] Lifecycle: untick, DOS session, hibernate and restart release held
  buttons and restore INT 6. Record what a button does while unloaded.
- [ ] Title and catalog text renamed; manual and Setup driver guidance updated
  where they name the PC1 mouse.

### Wave 2 — verification

- [ ] Host guard extending `tests/unit/t_pc1mouse.py`: detection precedes port
  access, INT 6 is saved and restored, shown to fail on a broken copy.
- [ ] 86Box run on both machines: movement, buttons, drag, detach.
- [ ] A field disk for a real machine, with a written checklist.
- [ ] Real PC1512 or PC1640: direction, sensitivity, both buttons, keyboard,
  detach. **Stays open until someone with the machine reports it.**
- [ ] Real PC1 re-check, or a recorded statement that it was not re-run.

## Verification

Every wave: build the driver and all four disk geometries, the fast tier,
`tools/kernsize.py` before and after, and the small build if the kernel moves.
Rows: `pc1mouse`, plus those naming driver tables and the catalog.
`make test-full` once before merge. MartyPC and QEMU runs do not model this
mouse, and 86Box agreement is not hardware evidence.
