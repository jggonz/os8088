# The MartyPC debugger

**Full documentation: [docs/MARTYPC-DEBUG.md](../../docs/MARTYPC-DEBUG.md).**
**What MartyPC does wrong that we would patch someday:
[docs/plans/MARTYPC-PLAN.md](../../docs/plans/MARTYPC-PLAN.md).**
Build it with `make marty` (or `./build.sh`); drive it with
`tools/os88marty.py`.

This directory is the *whole* of os8088's changes to
[MartyPC](https://github.com/dbalsom/martypc) — a debug server for its
headless frontend, so a host process gets memory, registers, I/O ports,
breakpoints, single-step and cycle counts on a running os8088 with **no code
in the guest at all**.

| | |
|---|---|
| `UPSTREAM` | the pinned commit. Editing it is a deliberate act, not maintenance |
| `debug_server.rs` | the new module, copied in whole |
| `patches/` | everything else: the upstream files that had to change, plus `devices/sblaster.rs`, the Sound Blaster upstream does not have, `04-floppy-disk-timing.patch`, the platter, `05-fdc-recal-one-interrupt.patch`, one IRQ6 a recalibrate rather than upstream's two, and `07-v20-mode-flag-protect.patch`, the V20's MD flag write-protected outside BRKEM as the chip does it (upstream let POPF clear it, so every 8086/286/386 FLAGS probe called a V20 a 386), and `08-hlt-override-lost.patch`, a HLT whose INTR is gone by the end of the instruction HALTING as the 8088 does (upstream halted the prefetcher and not the CPU, so the next queue read spun for ever inside one step and the debug server never answered again - `vidspkunmute`'s *"the debug server is gone (TimeoutError)"*, about one run in two at 11 kHz under load), and `09-mpu401-uart.patch`, `devices/mpu401.rs`: an MPU-401 in UART mode that upstream does not have and that RECORDS every byte it is sent, with its emulated microsecond, for the debug server's `midi` command (SPEC.md 34.13 - os8088's MIDI out is otherwise untestable here, since there is no synthesiser to hear and the bytes are the behaviour), and `11-keyboard-hold-scancode.patch`, the keyboard holding a scancode in a 16-byte FIFO until the PPI has acknowledged the last one (upstream overwrote a one-byte buffer and the PPI dropped any byte that arrived inside the ISR's latency, so a held key's break landing just after a typematic repeat was lost - docs/plans/MARTYPC-PLAN.md 2), and `13-hercules-page1-lone-card.patch`, the Hercules's page 1 at B8000 claimed again ONLY WHERE NO OTHER CARD HAS MAPPED IT, and decoded only while 3BFh bit 1 allows it (patch 02 had taken it off the bus for the two-card machine; the Video Player's page-ahead, SPEC.md 98.3.8.3, is the guest that writes there), and `14-keyboard-byte-pacing.patch`, queued key events and the bytes they become reaching the PPI at most one a millisecond of GUEST time, the keyboard's serial rate (upstream took one event per `machine.run()` call, which the debug server's `advance` makes every 0.25 ms, and handed each byte over the instant the last was acknowledged - so a scripted burst nested one ROM int 09h inside the next, after its `sti`, until the stack it landed on overran: SPEC.md 9.8.2, `soak -k kbdburst`), and `15-serial-mouse-wheel.patch`, the Microsoft serial mouse sending an IntelliMouse (`MZ`) FOURTH byte - its low nibble the wheel - when the debug server's `mouse` request carries `wz` (upstream's mouse is three bytes only, and so is QEMU's msmouse, so nothing here could put a serial wheel on the wire; a machine that never asks sends exactly the three-byte stream it always did: SPEC.md 9.5.5, `soak -k wheel`), and `16-pit-mode3-parity.patch`, the 8253's mode 3 choosing count-by-two on the count IN EFFECT rather than the one just written (upstream tested the new register while the counting element still held the old value, so an even count written in the one PIT clock after an ODD value's reload sent an odd element down the by-two arm - it never reached 0, and the speaker stuck high until the next odd divisor: isoTron's crash glide lost two ticks one run in four, `soak -k isotronsound`, which a loaded box only made likelier by moving where the guest's keystrokes landed), and `17-picomem.patch`, `devices/picomem.rs`: a PicoMEM running ITS OWN FIRMWARE - `libpmhost`, os8088's `tools/picomem`, loaded at run time with `dlopen` so the build has no dependency on it - under a `[machine.picomem]` key. It answers the ports no other device claims, hears every write (a 1.x snoops the 8237 that way), maps D0000-EFFFF charged its firmware's own wait states, mirrors its IRQ levels into the PIC and answers a 2.x's DRQs from the 8237; `os88marty.launch` hands a `_pm1`/`_pm2` machine `$OS88_PMHOST` and a private microSD (`$OS88_PMSD`), and `soak -k pmmarty` is the row (docs/plans/completed/PICOMEM-EMU-PLAN.md), and `18-zip-lpt.patch`, `devices/zip.rs`: an Iomega Zip drive (VPI0 and VPI2) on the LPT card over a host image, with an optional bidirectional port, the `[machine.zip]` key, and the debug server's `zip_stats`, `zip_eject`, `zip_insert` and `zip_wp` (SPEC.md 138.8; `soak -k 'zip*'`), and `19-game-port-debug.patch`, the IBM game port settable from outside: `GamePort::set_axis_raw`/`set_buttons_raw` ignoring the controller layout (all four pots and switches are wired on the card) for the debug server's `joy` verb - sticks in -1..1 units or raw ohms, the four buttons as a mask, the state read back; the `*_joy` machines carry the `game_port` overlay (SPEC.md 137.7, docs/MARTYPC-DEBUG.md) |
| `configs/` | the machine configs (docs/MARTYPC-DEBUG.md's *The list*), the first shaped after docs/FIELD-MACHINES.md's 5150 |
| `roms/` | **gitignored, and you supply it** — see the note at the bottom |
| `build.sh` | clone at the pin, patch, stage a run tree, build |

**Adding a patch that touches a file an earlier patch already touches is the
trap here, and it has been sprung twice.** `build.sh` applies `patches/*.patch`
in glob order onto a tree reset to the pin, so patch 04 is applied to
**pin + 01 + 02 + 03** — but a bare `git diff` in `build/martypc/src` is taken
against the *pin*, so for any file 01 also edits it silently emits 01's hunks
as well and the next clean build dies with `patch does not apply`. Regenerate
against the right base:

```sh
cd build/martypc/src
git stash                                  # your changes, briefly
git checkout --force $PIN && git clean -qfd
cp ../../../tools/martypc/debug_server.rs crates/binaries/martypc_headless/src/debug_server.rs
for p in 01 02 03; do git apply ../../../tools/martypc/patches/$p-*.patch; done
git add -A && git commit -qm "pin + 01/02/03"  # <- your patch's base
git stash pop
git diff > ../../../tools/martypc/patches/NN-yours.patch
```

Then throw the temp commit away and run `make marty` — a clean build from the
pin is the only thing that proves the patch applies.

**Several instances run side by side, and that is why `debug_server.rs`
changed rather than only the Python.** `MARTYPC_DEBUG_ADDR=127.0.0.1:0` asks
the OS for a free port under the bind and `MARTYPC_DEBUG_PORTFILE=<path>` gets
the one it picked — the only allocation that cannot race, because a client
probing for a quiet port has let go of it before the emulator binds. A bind
that fails now prints to **stderr** and exits, instead of logging at a level
that may be off and running on unreachable for ever; a **second client** is
accepted and refused with a sentence naming the one that holds it, instead of
being left in the accept backlog to hang; and `ping` reports the process's own
pid, so a launcher can prove it is talking to the emulator it started rather
than infer it from a cycle count. `os88marty.launch` does the rest — a
directory per instance, a registry, orphan reaping — and
[docs/MARTYPC-DEBUG.md](../../docs/MARTYPC-DEBUG.md)'s *Several at once* is the
account.

**Reach for this first** when what you are testing runs on an 8088 — all
three of SPEC.md §39's adapters, VGA mode 12h included — screenshots included (`os88marty.py shot out.png` reads the
framebuffer out of VRAM, so there is no reason to start QEMU to look at a
screen) and sound included (`MARTYPC_WAV=` captures one wav per source, and
the `os8088_5150_sb` machine has a PC speaker, an OPL2 **and** a Sound
Blaster). **Its floppy now turns** — `patches/04-floppy-disk-timing.patch`
gives the drive a platter, a data rate, a seek and a configurable interleave,
so a read costs revolutions instead of arriving instantly
(docs/MARTYPC-DEBUG.md). On the IBM ROM `tests/sysbench`'s whole raw
`int 13h` block lands within one measurement quantum of the field machine's
own report off the identical image — seven of thirteen rows exactly — and the
boot at **188 ticks against 205**, where it used to be 41
(PERFORMANCE.md Sets 35/37). What that does *not* buy is a source of truth
about the CHIP: what a real 765 puts in ST1, or whether a real drive returns
short, is the 5150's question. What the **ROM** does is reproduced, because
MartyPC runs the ROM — §18.91's `AL` bug shows here.

**The period-accurate machines need the ROM below.** Without it only the
GLaBIOS twins run.

**"GLaBIOS abandons a floppy operation after ~250 ms" was THIS EMULATOR'S
defect, and `patches/05-fdc-recal-one-interrupt.patch` fixes it.** It stood
here for a long time as a property of the BIOS. GLaBIOS's wait for IRQ6 is 37
ticks, two seconds, the same as IBM's. What gave up after ~250 ms was its
5-tick wait for the RESULT phase, which it reached early because upstream
MartyPC raises TWO IRQ6s for one RECALIBRATE, one when the command is taken
and one when it completes. The spare one left the BDA's working-interrupt
flag (`0040:003E` bit 7) set, so the next `int 13h`'s wait returned at once
and polled for results mid-transfer. Any read that waited most of a
revolution for its first sector then answered `80h`. A reset clears the
calibrated bits, so the retry recalibrated and was poisoned again. The kernel
saw three failures and SPEC.md 18.91's per-sector fallback, ~800 ms on a
first B: mount. The IBM ROM sees the same stale flag and survives it: it
seeks first, and its result wait outlasts a revolution. A real 765 raises
one interrupt for a recalibrate, at completion.

**What the guest WROTE to a floppy is a different question, and `flush`
answers it.** MartyPC keeps a mounted image in RAM and never writes it back —
that is the eframe frontend's Media ▸ Save Floppy As, which a headless run has
no way to reach — so the debug server grew the same `fluxfox::ImageWriter`
call as a command, and `tools/os88flush.py` is the client: `diff` for what
changed since the mount, `ls`/`get` for the volume read with no kernel code
involved, `verify` for `os88disk.py`'s structural fsck. It is the only route
to os8088's write path that is not also os8088's read path.

## The IBM BIOS is not in this tree

`roms/` is gitignored and ships empty. The BIOS is IBM's, IBM has never licensed
it for redistribution, and CONTRIBUTING.md puts the whole tree under one MIT
file — which is a grant this project cannot make for someone else's ROM. The
same reasoning already kept the IBM/Xebec hard disk controller out
(docs/MARTYPC-DEBUG.md).

The `_gla` and `os8088_xt_*` machines use **GLaBIOS**, which MartyPC bundles,
and they build and run with nothing added. The period-accurate ones
(`rom_set = "ibm5150_82_v4"`) need your own dump of the 27 OCT 82 5150 BIOS:

```
tools/martypc/roms/BIOS_IBM5150_27OCT82_1501476_U33.BIN
8192 bytes, md5 f453eb2df6daf21ec644d33663d85434
```

`build.sh` names the file and this checksum if it does not find one.
