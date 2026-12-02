# Christmas Tree Decorator: discovery

What the checkout said before anything was designed (2026-12-01, main
`3e8378e86`). Four read-only scouts produced the detail; this is the short
form the brief's section 1 asks for. Numbers are from source unless marked
measured (M) or estimated (E).

## 1. What is reused, and why

| source | reused for | reason |
|---|---|---|
| `apps/cc/crt0.asm`, `os88.h`, `os88thunk.asm`, `Makefile.inc` (`CC_PACKAGE`) | the package frame | the only supported C build; one translation unit, gate and overlay cut included |
| `apps/boratype/boratype.asm`, `bt_platform.c` | shim and callback layout | closest shipped C app: overlay as a part, lazy art parts, timer, wake, close, fullscreen latch |
| `apps/breadxt/draw.inc` (`BX_CORE_ONLY`, `BX_ART2`) | the paint band and its commit | composes in the card's planar format, commits with `OSAPI_GFX_BLITP` under any clip region, has the 1bpp and BLIT4 fallbacks |
| `apps/cc/gk.h`, `gk.inc` | beveled buttons, tabs, panels, data-driven scenes | the kit Byteopoly's concept-matched face was built with |
| `apps/boratype/bt_native.inc` (`bt_scene_copy`, the `OSAPI_DECOMP` bridge, the other-instance walk, `od_enter`/`od_back`) | picture copy into the band, LZ4 decode, read-only second instance, the data folder | each is the proven form of a thing this app needs |
| `apps/boratype/bt_files.c`, `bt_codec.c`, `tests/boratypefiles/` | A/B generation saves and their fault test | previous copy always survives a failed write |
| `apps/cc/gkmus.inc`, `tools/os88gkmus.py`, `apps/boratype/bt_music.inc` | the sequencer, its compiler, pause | 893 bytes of player already driving FM and speaker |
| `drivers/sound` MPU verbs, `apps/midirack/mrmid.inc` (as a pattern), `tools/os88midi.py`, `tools/os88midsong.py` | hardware MIDI out, SMF reading, the GM-to-FM patch bank, CC0 arrangements | MIDI needs no OS change; the host side already reads and writes SMF |
| `tools/os88lz.py`, `tools/pxsart.py` | LZ4 at build time, a Pillow-free PNG reader | `make` never opens a generator or Pillow |
| `tools/os88disk.py`, PageDesk's 360 KB pair | four-geometry disks, the split-media precedent | a file cannot span floppies |

Not reused: the SPEC 53 exclusive fullscreen bracket (it parks the desktop
and the window timer the music runs on), MIDIRack's guest SMF sequencer (a
host-compiled stream is a tenth of the size), `bx_spr` for room items (about
100 cycles a pixel and a 120-pixel width limit).

## 2. The C subset and its rules

SmallerC, tiny model, cdecl, 16-bit `int` and near pointers, signed `char`.
The gate (`tools/cc8086.py`) refuses: the address of an automatic (SS is not
DS), any `movs/stos/scas/cmps` (so no struct assignment, argument or return),
`long`/`float`/bit-fields, and a frame of 96 bytes or more. Far data is
reached with `os88_peek/poke`, `os88_seg_get/put`, the `_seg` file calls or
assembly. Callbacks arrive through crt0 trampolines with the gfx lock held
(except `os88_onwake`). The UI task's stack is 512 bytes, of which the kernel
has been seen to use 246. A heap claim can move: every one is declared
movable with `os88_onmove` re-reading its segment, or pinned with a reason.
On kern_mega a claim may be a selector, so no arithmetic on segments.

## 3. Size limits and floppy behaviour

Resident image + bss: 65,024 bytes. One overlay segment, 65,024 bytes
unpacked. One part: 65,024 bytes unpacked (983,040 with `OP_BIG`, which C
cannot walk). 64 parts. 8 heap claims per instance (12 on kern_mega). A lazy
part is re-read from the package file BY NAME in the instance's current
folder: nothing checks that the disk is the same one, reads are not
re-validated after a swap (writes are), and there is no insert-disk prompt.
The eager overlay is in memory from launch and survives a swap.

## 4. Graphics

One fixed 16-colour EGA palette on every adapter; index 13 is the art key;
no palette changes inside a window. VGA 640x480 and EGA 640x350 at 4bpp
planar, CGA 640x200 and Hercules 720x348 at 1bpp, VESA up to 1024x768 where
the planar blit refuses and the band falls back to BLIT4. Content of a
desktop-sized window: VGA 640x418, Hercules 720x288, CGA 640x142; the native
fullscreen latch gives the whole screen. Drawing is clipped by the window
manager; a package repaints its own damage and self-invalidates by drawing
under `os88_wm_clip_set`. Band glyphs are at most 16 pixels wide; the shipped
strikes are the kernel 8x8, the WIN16 dialog and system fonts (8 to 16 px)
and Liberation serif/sans (6 to 24 px).

## 5. Audio

Speaker tone tier (`OSAPI_SND_TONE`, priorities and self-expiring leases),
OPL2 through `OSAPI_SND_FM` (present on AdLib and every Sound Blaster),
MPU-401 UART through `SOUND.DRV`'s `SNDV_MID*` verbs. The game-kit sequencer
steps from the 18.2 Hz window timer; a long paint or any floppy read stops
it (Boratype measured about 7.3 s across a full paint, M), so music must be
serviced between render strips and nothing may read a disk during play. The
MPU owner is the caller's segment and a C region can move, so the claim is
held through a pinned 512-byte buffer.

## 6. Commands

    make deps && make                 # baseline, fast tier included
    make xmastree                     # build/xmastree.o88
    make xmastreedisk                 # build/xmastree{,120,720,360}.img (+ content disks)
    make test TESTAPPS=build/xmastree.img          # QEMU VGA, QMP at build/qmp.sock
    make marty                        # MartyPC, the 4.77 MHz instrument
    python3 tools/os88marty.py launch build/os8088.img --apps build/xmastree.img --machine os8088_xt_vga_144
    python3 tools/os88test.py soak -k 'xmastree*'  # final pass only

## 7. Initial budget

Memory, 640 KB XT, VGA, editor open (E, to be measured at Gate B): region
65 KB, eager carve about 140 KB (core art, music, overlay), band 16 KB, room
base 83 KB, tree up to 45 KB, decoration bank up to 64 KB: about 410 KB of
the roughly 515 KB free before launch (M, Breadboard's figure). Mono machines
need about a third of the art memory.

Disk (E, from the concept board converted at room size, lz4): a colour room
about 30 KB, a colour tree about 10 KB, a mono room about 10 KB; the package
file about 250 KB; the whole set about 1.1 MB. One 1.44 MB or 1.2 MB disk;
two 720 KB disks; several 360 KB disks. 100 KB is held back for integration.
