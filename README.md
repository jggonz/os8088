# os8088

This is a hobby project. I rely on AI to speed up the work (including the
writing and maintenance of the webpage and the markdown files you see here).
If you spot a mistake, you're welcome to contribute a fix in the form of a PR.

## Contributing

Patches welcome — and you do not need to already know 8086 assembly.
**[CONTRIBUTING.md](CONTRIBUTING.md)** walks through contributing with a
coding agent (**Claude Code** or **Codex**) on **macOS, Linux or Windows**:
toolchain setup per platform, the rules the assembler enforces, how to boot
and drive the OS headlessly to verify a change, and what a reviewable pull
request looks like.

```
git clone https://github.com/jggonz/os8088.git && cd os8088
git config core.hooksPath .githooks     # one-time: secret-scan hook
make && make run                        # build, then boot it in QEMU
claude                                  # ...or: codex
```

---

> **This is an experimental project, written with AI.** Essentially all of the
> code, and these docs, were produced by coding agents (Claude Code and Codex)
> under human direction and review. It exists for hobbyists, retrocomputing
> enthusiasts and nostalgia — not for production use, and not as a claim of
> hand-written craftsmanship.

A Macintosh System 1-style graphical operating system for the Intel 8086,
written in real-mode assembly and booted from a floppy. 640x480, 16 colors,
overlapping draggable windows, pull-down menus, closable multi-instance
apps, a dock — and pre-emptive multitasking, which the real 1984 Macintosh
never had (switchable to cooperative from the Control Panel, if you want to
feel what they were up against).

## 💾 New: boot it from a USB stick or a CD — no floppy drive needed

[![Live USB](https://img.shields.io/badge/Live_USB-os8088--usb.img-2ea44f?style=for-the-badge&logo=usb&logoColor=white)](docs/LIVE-MEDIA.md)
[![Live CD](https://img.shields.io/badge/Live_CD-os8088.iso-1f6feb?style=for-the-badge)](docs/LIVE-MEDIA.md)
[![The guide](https://img.shields.io/badge/How%3F-docs%2FLIVE--MEDIA.md-e36209?style=for-the-badge)](docs/LIVE-MEDIA.md)

> [!TIP]
> The whole OS and **every application** — both word processors, Frotz, the
> CP/M emulator, the Commodore 64, all the games — on one bootable image
> that starts straight into the desktop as drive **C:**, on a real PC
> (legacy BIOS), in QEMU, or burned to a CD-R.
> **[docs/LIVE-MEDIA.md](docs/LIVE-MEDIA.md)** walks through all of it:
> grab the images from a [release](https://github.com/jggonz/os8088/releases)
> or `make live`, then `make imager` guides you through writing the stick on a
> Mac — it shows only the drives that could be the right answer, makes you
> type the disk's name before erasing anything, and verifies every byte it
> wrote by reading it back.

```
make          # build all nine floppy images
make run      # boot it in QEMU (with an emulated serial mouse)
make run-640  # the same, on a 640KB machine
make run-720  # the same, off the 720KB pair
make run-120  # the same, off the 1.2MB 5.25" HD pair. RUNAPPS120=<img>
              # swaps the B: floppy, so any 1.2MB app disk can be looked at
make xt       # boot the 360KB image on an emulated IBM PC/XT in 86Box
make xt-640   # the same XT with a full 640KB of RAM
make wireball-pair # two 86Box XTs linked over COM2 for WireBall (86Box 6.0+)
make wirefleet-pair # two 86Box XTs linked over COM2 for WireFleet
make wiregamesdisk # WireGames and the five games it opens (SPEC.md 155): one
              # floppy at 1.44MB, 1.2MB and 720KB, two at 360KB
make xt-mfm   # ...and a 20MB MFM hard disk on IBM's Fixed Disk Adapter
make xt-cga   # the same XT with a CGA card instead of VGA
make xt-hercules  # ...and the same XT with a Hercules card
make xt-ega   # ...and the same XT with an IBM EGA, at 640x350
make xt-multimon  # ...and an XT with BOTH mono cards, a monitor window each
make 286      # 86Box: 286 @ 12.5MHz, 1MB, VGA
make 386sx    # 86Box: 386SX @ 16MHz, 2MB, VGA
make 386      # 86Box: 386DX @ 25MHz, 2MB, VGA
make 486      # 86Box: 486DX2 @ 66MHz, 8MB, VGA, Sound Blaster 16
make pentium  # 86Box: Pentium @ 133MHz, 16MB, VGA, Sound Blaster 16
make xt-sound # the 640KB XT with a Sound Blaster 2.0 (OPL2 + DSP)
make xt-sound-1.44 # the 640KB XT with SB 1.0 and every app on a 1.44MB B:
make xt-wire  # the xt-sound XT with an NE1000 on slirp, ETHER.DRV
              # loaded at boot and a scratch B: for The Wire to write to
make 286-sound  # 86Box: the 286, with a Sound Blaster 16
make 386-sound  # 86Box: the 386DX, with a Sound Blaster 16
make worddisk # build the Microsoft Word floppy, all four geometries
make scribedisk # ...and Scribe's, the fork of Word that inserts pictures
make xt-word  # 86Box: the 640KB XT with the Word disk in B:
make 386-word # 86Box: the 386DX with the Word disk in B:
make zdisk    # build the Frotz story floppies (fetches the stories first)
make xt-z     # 86Box: the 640KB XT with a story disk in B:
make 386-z    # 86Box: the 386DX with a story disk in B:
make cworddisk  # build the floppy for the word processor written in C
make 386-c-word # 86Box: the 386DX with that disk in B:
make runcpmdisk # build the RunCPM floppies - the CP/M 2.2 emulator, its
                # overlay, DR's CCP, the master disk as CP/M drive A, and
                # the CP/M games and applications beside it (make cpmsw
                # fetches those; the 1.44MB and 1.2MB disks carry the most)
make xt-runcpm  # 86Box: the 4.77MHz XT with the 360KB RunCPM disk in B:
make 286-runcpm # 86Box: the 12.5MHz 286 with the 720KB one - arcade games
make 386-runcpm # 86Box: the 386DX with the 1.44MB one - everything
make drmarcodisk # native XT DrMarco on its own floppies: 320x240 VGA /
                 # color CGA. It is on the apps disks too; apps/drmario/README.md
make excitebikedisk # native XT motocross racer (VGA, CGA and Hercules;
                 # five courses, opponents, sound), four floppy geometries:
                 # original art and sound, nothing external -
                 # see apps/excitebike/README.md, SPEC.md 102;
                 # `make excitebikegeom` boots each geometry, `excitebikevideo`
                 # / `excitebikeperf` are its gates
make xt-excitebike # 86Box: the 4.77MHz VGA XT with the 360KB Excitebike disk
                 # in B: (double-click EXCBIKE.O88)
make paccmandisk # build the PaccMan floppy - a second Pac-Man, in C: the
              # Namco arcade layout from Andre Weissflog's pacman.c, in all
              # four geometries (paccman.img, paccman720/120/360.img)
make xt-paccman # 86Box: the 4.77MHz XT with the 720KB PaccMan disk in B: -
              # the machine the "more performant on XTs" question was about
make 386-paccman # 86Box: the 386DX/25 with the 1.44MB disk in B: - full speed
make xt-pixelstein # 86Box: the 4.77MHz 640KB XT on CGA with games360.img in
              # B: - Pixelstein 3D (double-click PXSTEIN.O88), whose F is
              # the CGA 320x200x4 bracket and whose Mode row's second item
              # the 160x100x16 retime (SPEC.md 97.15)
make xt-pixelstein-herc # ...the same XT on a Hercules: F takes the box
make isotrondisk # isoTron, a light-wall duel on a raised 3D slab (SPEC.md 108):
              # the package and its README in all four geometries
              # (isotron.img, isotron720/120/360.img). It is on the apps
              # disks and games360.img too; apps/isotron/README.md.
              # `make isotrontest` runs its gates (the host model, then
              # seeded games, pictures, toggle, flow, sound, keys and pace
              # on MartyPC); `tests/isotron.py --perf all` is the XT audit
make xt-isotron # 86Box: the 4.77MHz 640KB VGA XT with isotron360.img in B:
              # (double-click ISOTRON.O88; F is the 320x200x16 bracket)
make xt-isotron-cga # ...a 640KB CGA XT: 1bpp windowed, F the 320x200x4 palette 1
make xt-isotron-herc # ...a Hercules XT: F takes 720x348 at 2x by 1.5
make xt-isotron-ega # ...the 256KB IBM XT with a real EGA: F is a same-mode
              # bracket in 16 colours at 640x350
make pmcbandbench # its band composer's benchmark, under QEMU -icount shift=3
make c64disk  # build the C64 floppy - a Commodore 64: the package, its
              # overlay; the KERNAL/BASIC/CHARGEN ROM rides INSIDE the
              # package as an embedded part (SPEC.md 20.12)
              # (make c64rom builds that from the ROMs in apps/c64/rom/)
              # ...in all four geometries: c64.img, c64720.img, c64120.img,
              # c64360.img
make xt-c64   # 86Box: the 4.77MHz XT with the 360KB C64 disk in B: - where
              # the speed figure on the status row is the one that matters
make 286-c64  # 86Box: the 12.5MHz 286 with the 720KB one
make 386-c64  # 86Box: the 386DX with the 1.44MB one
make apple2disk # build the Apple II Plus floppy - a 48K II+: the package,
              # WELCOME.BAS, COPYING and README.TXT in one APPLE2/ folder;
              # Applesoft, the Monitor and the character generator ride
              # INSIDE the package as an embedded part (SPEC.md 20.12),
              # and so does its overlay (SPEC.md 73.14.2).
              # The ROMs are Apple's and are FETCHED at a pin, never
              # committed - make apple2rom does that, and a tree with no
              # network and no build/apple2-rom/ cache cannot build it
              # ...in all four geometries: apple2.img, apple2720.img,
              # apple2120.img, apple2360.img
make xt-apple2 # 86Box: the 4.77MHz XT with the 360KB Apple II+ disk in B: -
              # where the speed figure was measured, and it is 0.4% of a
              # 1.02MHz Apple, so the status row reads 0%
make 286-apple2 # 86Box: the 12.5MHz 286 with the 720KB one
make 386-apple2 # 86Box: the 386DX with the 1.44MB one
make weavedisk # build the Weave floppy - web-style apps compiled to a .WAB
              # bundle and run natively: the runtime, its two companion
              # modules, three demo bundles, LOOM (the in-OS IDE that edits
              # and packs them), the sources they were built from and a
              # CATALOG.TXT saying what is on it. One folder, which the
              # catalogue explains. All four geometries.
              # BUNDLES='path/to/MYAPP.WAB' adds your own
make xt-weave # 86Box: the 640KB 4.77MHz XT with the 360KB Weave disk in B:
make 386-weave # 86Box: the 386DX with the 1.44MB one
make xt-weave-256 # ...and the 256KB XT, which holds exactly ONE Weave app:
              # the second one refuses before it touches the disk, with the
              # arithmetic on the glass
make loomdisk # the IDE's own floppy: LOOM and the runtime beside it, with
              # the demo sources flat, in all four geometries
make 286-525-z    # 86Box: the 1.2MB 5.25" 286 with a 1.2MB app disk in B:
make 286-525-word #   instead of the apps floppy - one per application disk:
make 286-525-cword#   -z -word -cword -runcpm -c64 -weave -loom -all. The
make 286-525-all  #   ONLY machines that read a 1.2MB disk (an XT cannot)
make redlinedisk # REDLINE CPU/graphics lab, four disk sizes; R runs, S saves
make redline-profile # record the cycle-accurate 4.77 MHz MartyPC reference
make pixeldisk # PiXEL, the image viewer, with its sample gallery in PICTURES/,
              # four disk sizes
make xt-pixel # 86Box: the 4.77MHz 640KB VGA XT with the 360KB pixeldisk in
              # B: (double-click PIXEL.O88, or a picture in PICTURES/)
make 386-pixel # 86Box: the 386DX/25 with the 1.44MB pixeldisk in B:
make xtmp3disk # XTMP3, the MP3 player, with its three demo songs in MEDIA/,
              # four disk sizes
make allapps  # every program on a set of floppies - both word processors,
              # Frotz, RunCPM, the Commodore 64, PaccMan and the Weave
              # family included - apps-all-1.img, -2.img, ... at 1.44MB and
              # apps-all-120-N.img at 1.2MB. A disk is added when the
              # programs need one; CONTENTS.TXT on each says what is where
make live     # the live media (docs/LIVE-MEDIA.md): os8088-usb.img, a
              # bootable hard-disk image for a USB stick, and os8088.iso,
              # the same image as a live CD - the whole OS and every app
              # on one C: drive (make usb / make iso build them singly)
make setup-media  # bootable installer floppies, USB images and CD ISOs
                  # for 8088 real mode and 286+ protected mode
make imager   # macOS: os8088 imager discovers floppy/USB/CD devices and
              # offers compatible built images (docs/IMAGER.md); asks the
              # geometry a period ROM reports before writing a CompactFlash
              # card for an XTIDE machine (SPEC.md 80.5)
make burn     # macOS: interactively write the stick / burn the CD, with a
              # typed confirmation and a read-back verify
make test     # boot headless with a QMP socket for scripted testing
make debug    # boot with QEMU halted, waiting for gdb on :1234
make marty    # a cycle-accurate IBM 5150 (MartyPC) with a debugger attached -
              # memory, registers, breakpoints, single-step, cycle counts,
              # and no code in the guest. THE FIRST TOOL TO REACH FOR when
              # what you are testing runs on an 8088 (docs/MARTYPC-DEBUG.md)
make clean
```

`make` builds the nine shipping floppies and needs nothing but `nasm` and
`python3`. The disks that carry the C applications — `cworddisk`,
`runcpmdisk`, `allapps` and the live media (`make live`) — automatically run
`tools/setup-cc.sh` when the compiler is missing. It fetches and builds it
into `build/cc`, and nothing else in the tree depends on
it. `runcpmdisk`, `allapps` and `live` also fetch RunCPM's command processor
and master disk (`make runcpm-src`) and the CP/M software that rides beside
it (`make cpmsw`); none of it is committed here.

![what it looks like: gray dithered desktop, menu bar, drive icons, Note Pad,
Timer, Bounce, Control Panel and Task Manager windows, and the dock
strip](docs/screenshot.png)

## Writing real media: the disk imager

To install os8088 on a hard disk, run `make imager` on a Mac and choose
**Build Setup installer images for floppy, USB and CD**. Select a writer,
then choose the Setup image for the machine's kernel edition. USB and CD
include the full software library and supporting media for offline installation.
Boot the medium and pick a separate hard disk in the fullscreen wizard. [Setup media guide](docs/LIVE-MEDIA.md)

`make imager` is the one tool for putting any built image on any real medium
from a Mac ([docs/IMAGER.md](docs/IMAGER.md)). It scans what is plugged in,
lists the images that fit each device, and never writes anything until you
have typed the target's identifier back at it. Every write is read back and
its SHA-256 compared, so a stick or card that silently drops bytes is caught
before you carry it to the machine.

| medium | what to plug in | what it writes |
|---|---|---|
| a floppy | a USB floppy drive with a disk in it | the floppy image whose geometry matches the disk: 1.44MB or 720KB on most USB drives, 360KB and 1.2MB where the drive can |
| a USB stick | any removable USB flash drive | `os8088-usb.img`, the live disk (`make live`) -- boots any legacy-BIOS PC straight into the desktop as C: |
| a CD-R | a CD burner | `os8088.iso`, the live CD, burned and verified by macOS's own `drutil` |
| **a CompactFlash card** | the card in a USB reader | the same live image, **rewritten for the geometry the card's BIOS reports** |

The last row is how os8088 gets onto a **Book8088** -- the 8088 laptop that
boots CompactFlash through the XTIDE Universal BIOS -- or onto any XT with an
XTIDE card. A modern PC derives a drive's geometry from the image's partition
table; XTIDE reports the *card's own* geometry instead, so the image has to be
written to match it or the machine answers `Not bootable`. The imager asks
one extra question for a card: it suggests what XTIDE reports for a card of
that size, and you confirm it or type the heads and sectors from the card's
datasheet. It cannot read them itself -- a USB reader does not pass the
card's identity through. A 256MB SanDisk, for example, reports 16 heads and
32 sectors, and the Book8088 boots the image written that way. Only the
first 32MB of the card is used; the rest is untouched.
(`python3 tools/os88disk.py --retarget os8088-usb.img --geometry 16/32 -o
cf.img` is the same rewrite for `dd` users and other platforms;
SPEC.md 80.5 is the design.)

A **USB mouse** works in the Book8088's USB socket too: open the Control
Panel's Drivers page, tick **USB Mouse**, and plug a mouse in -- it is found
when it is plugged, not only at boot. The socket is a CH375 chip that the
Book8088's BIOS uses for flash drives, so the driver leaves a flash drive
alone. It has been exercised against a model of the chip rather than a real
Book8088, so a report from one is welcome (SPEC.md 9.12).

A **CGA light pen** can click and drag on a CGA CRT used as the primary
display. Enable **CGA Light Pen** under **Control Panel → Drivers** and press
the pen switch against a bright area. [Light pen guide](tools/guide/manuals/LIGHTPEN_DRV.md)

A **Microsoft InPort bus mouse** works through its own card, and so does the
mouse **SoftPC** gives a PC on a Macintosh: load **InPort Bus Mouse** on the
Drivers page. It finds its interrupt line itself. [InPort guide](tools/guide/manuals/INPORT_DRV.md)

An **EMS board** -- a Lo-tech 2MB board, or a PicoMEM's EMS -- gives programs
up to 4MB of expanded memory, even on an XT: tick **EMS** on the Drivers page.
It looks for the board at its usual places (ports 260h-26Ch, frame E000h,
D000h or C000h) and needs no setting. Programs that use it are still to come;
the driver is the first step (SPEC.md 107).

## What it does

Boots straight into the GUI, and boots *clean* — nothing is running, and
everything is launched from the menus. The classic Mac interactions are all
here: windows you drag, raise, close and minimize; pull-down menus that
belong to whichever application is in front; desktop drive icons; a dock; and
a Standard File dialog for opening and saving.

**System**

- **Pre-emptive multitasking** off the 18.2Hz PIT tick — 12 task slots. The
  Control Panel switches it to cooperative, with a watchdog so a task that
  never yields still can't take the machine.
- **Apps as instances**: up to 12 live at once, several copies of one app
  included, each with its own window, task and memory. The dock carries a
  tile per instance.
- **Task Manager** — live CPU and RAM, one row per instance, with the work
  done inside an app's window callbacks billed to that app.
- **Control Panel** — Scheduler, Buffer, Display, Sound, Date/Time and optional
  [Spanish and French keyboard layouts](docs/KEYBOARDS.md).
- **Desk Calendar** — the first *Sticky App*: a widget
  in `STIKAPPS/` on the system disk that lives ON the desktop, under every
  window, with no frame and no dock tile - three white cards (today and a
  Monday-first month with a dot under each busy day; the chosen day's
  appointments and your tasks with real ticks; a reminder card that rings,
  with Snooze and Dismiss) and a name tag that turns into a handle to drag
  it or close it while the pointer is over it. Its keys and menus are its
  own once it is clicked. Once opened it comes back at every boot where it
  was left, and a widget that has gone missing becomes a desktop shortcut
  with one message rather than stopping the boot. `apps/os88stik.inc` is the
  shared half a new widget includes (SPEC.md 110).
- **Sticky Note** — the second Sticky App: a pinned note pad on the desk, a
  sheet on a stack of sheets with its corner turned, showing one note at a
  time with `< 1 / 3 >` to page through them, and an editor window behind it
  with the notes listed beside the page. A note's first line is its title,
  `[ ]` at the start of a line makes a check box, and a click ticks one on
  the pad or in the editor. On VGA and EGA each note has a paper - yellow,
  pink, green, blue or white (SPEC.md 110.13).
- **Desk Clock** — the third Sticky App: a clock on the desk in nine faces -
  three dials (Classic, Memphis '80, Neon '90) and six digital (Mono
  Digital, Casio LCD, Casio VGA, Red LED, Amber LED, Flip Clock) - at three
  sizes, with seconds or not, 12- or 24-hour, and a daily alarm with Snooze
  and Dismiss. `Clock face only` leaves just the face on the desk; a double
  click, the gear or Enter opens `Desk Clock Settings`, whose gallery
  previews every face and whose changes preview on the desk before OK. In
  colour on VGA and EGA, in black, white and greys on CGA and Hercules
  (SPEC.md 110.14).
- **Menu bar clock** — read from the hardware RTC at boot if the machine has
  one, kept from the PIT after that, and settable.
- **A system clipboard**, shared across apps.
- **Typefaces** — **ten** `.F88` faces in `SYSTEM/FONTS/` on the system disk (on the
  office disk at 360KB, SPEC.md 24.3.1.5), found
  at run time by any app that asks: Charter and the house 8x8 cell, a Times, a
  Helvetica and a Courier, two more text faces and three monospaces, each
  fitted onto an 8-pixel grid from an open outline font (SPEC.md 6.4.1). The
  kernel keeps its 8x8 cell for chrome; an app composes a row in a real face
  and puts it down in one call. Double-click any `.F88` to open **Font
  Viewer**, which lists every installed family; click a family or use the
  arrow keys to switch, then type directly into its specimen.

**Disks and files**

- **FAT12 and FAT16, read and write.** The disks are ordinary volumes, so any
  PC, Mac or Linux box mounts them — and every byte read off one is still
  treated as hostile.
- **Hard disks** — mounts every FAT partition it finds, installs os8088 onto
  a drive, and boots from that partition.
- **A file manager per volume** — open, rename, delete, make folders, and
  Cut/Copy/Paste with drag and drop. Copies stream rather than having to fit
  in memory.
- **File associations** — double-click a document and it opens in its
  program, on any volume.

**Software**

Twenty-five loadable packages ship on the software disk, all closable and most
multi-instance:

- **Apps** — Note Pad (word wrap, DOS-readable text files), TeXPad, Paint,
  ArtfulType, Font Viewer, Fractal, Calculator, Sheet, Chart, Piano, Tracker
  (an Amiga MOD player with a playlist, windowed or full screen - it took
  ModPlug Player's windowed face when ModPlug retired), an Audio Player that
  streams a WAV off the disk and keeps playing while you work in another
  window, MIDIRack (a Standard MIDI File player with a channel rack, on an
  OPL2/OPL3 FM chip, a Sound Blaster's DSP or the PC speaker - or, chosen in
  its Settings, MIDI out to an MPU-401 and whatever module is on it, or a
  sample-based wavetable mixed for the Sound Blaster from a bank `make
  midibank` builds out of the GeneralUser GS soundfont - with ten demo songs
  in `MEDIA\MIDI`: Für Elise, The Entertainer, the Can-can and three more
  public-domain classics beside four originals), and the three that talk
  over the network —
  Browser, Telnet and an FTP server.
- **Games** — Minesweeper, Solitaire, Arkanoid, Missile Command, Dot Delirium,
  [Gorillas](apps/gorillas/README.md) (solo or two-player banana artillery, windowed
  or fullscreen; four-color CGA in fullscreen),
  Cyclone 88,
  Clear Skies, Tank Attack (a first-person wireframe tank duel that takes the
  whole machine, in 320x200 colour on CGA, Mode X on VGA and 640x200 mono in
  the middle of a Hercules), TameGram and Pixelstein 3D (a raycast
  first-person shooter in the shape of the 1992 one, priced for the 4.77 MHz
  8088 before a line of it was shaped - fullscreen in CGA 320x200x4, the
  160x100x16 text retime, the Hercules box or Mode X, and windowed as a 1bpp
  band: eight floors with textured walls, guards and dogs, sliding doors,
  keys and secret doors, a status bar, a Tab map of what you have seen,
  floor passwords instead of saves, a high-score table, and a timedemo - T
  on the title page - that prints the machine's own frame rate), and
  [isoTron](apps/isotron/README.md) (a light-wall duel against the computer on
  a raised slab drawn in 3D, every trail an extruded wall, and two wins in a
  row stacking the next arena one slab higher, a tower four levels tall; in a
  desktop window on every adapter and full screen in colour wherever the
  card has it - CGA 320x200x4, VGA 320x200x16, 16 colours on an EGA - with F
  to switch at any time. A step writes one column of the picture and redraws
  nothing, so the game keeps its pace on a 4.77 MHz XT).
- ...plus the Task Manager itself, and HELLO, a minimal package that exists to
  be the smallest thing the SDK can build.

**Pixelstein 3D on period hardware.** Which backend a machine shows is the
adapter's: on a CGA, F takes the game full screen in 320x200x4 and the Mode
menu's second item is the 160x100x16 text retime (a genuine CGA only); on a
Hercules, F takes the 720x348 box; on a VGA, Mode X; and windowed it is a
1bpp band on any desktop, or 16 colours on a VGA from a 286 up. `make
xt-pixelstein` (CGA) and `make xt-pixelstein-herc` (Hercules) are the two
86Box XTs to look at it on: 4.77MHz, 640KB on the `ibmxt86` board
(86Box's `ibmxt` caps at 256KB and rewrites 640 back) - the one change from
the tree's `xt-cga` and `xt-hercules` besides the disk in B:, because at 256KB
the game plays its flat-shaded rung with boxes for sprites and no gun (the
textured walls and the sprite set want ~262KB in all; MartyPC's 256KB 5150
shows that). Both boot to the desktop with the games disk in B:, and a
human double-clicks `PXSTEIN.O88` from there - 86Box takes no scripted
input, so these machines are for looking, and every frame number is
MartyPC's cycle-exact 640KB 5150's (`os8088_5150_cga_gla`, the gate's
machine). The Detail menu is a LADDER - textures at full rays, textures at
half (Low res), flat at full, flat at half - and Auto starts an 8086 full
screen at textures with half the rays at the full width and a window at
flat with half the rays, steps down when eight frames in a row miss 1/8 s,
and steps back up after a 10 s hold-down and 64 frames in a row under the
position above's own line: 111 ms onto textured half-rays, the budget over
the largest cost ratio measured between the two (1.125). On an 8086 the
ladder skips flat full-rays both ways - it is SLOWER than textured half-rays
there (164 ms against 114 on the CGA) - so a fight with two guards in the
face steps a 5150 from textured to flat half-rays, and the empty corridor
after it steps it back (SPEC.md 97.8). Wire (edges only) is one menu pick
away. **T on the title page is the timedemo**: it replays the two pinned
scenes unthrottled and prints frames, ticks and fps on the card, which is
how a 5150 owner reports the machine's number without an emulator. Tab is
the map, the arrows or WASD move, Ctrl fires, Space opens doors, 1/2/3 pick
the weapon.

**TeXPad** is the newest of them and a contributed one: a two-pane pad for a
small, paper-oriented subset of TeX — source on the left, the typeset page on
the right, and File > Export writing PDF 1.4 or PostScript Level 1 that a host
reader opens. The dialect is text, sections, quotes, lists and ruled tables,
with paper size, margins, gutter, facing pages and page numbers on the menus;
there is no math engine, no figures and no colour. `PAPER.TEX` and `GUIDE.TEX`
ride the software disk beside it, and `GUIDE.TEX` is the markup written up as
a document TeXPad sets.

Timer (a stopwatch) and Bounce (a square bouncing in its window) are
packages too, `TIMER.O88` and `BOUNCE.O88` on every software disk; they were
built into the kernel until it was asked what that cost. **Drivers** load the
same way packages do — hard disk, sound, and a serial debug monitor.

**Frotz** ships separately, on a story floppy of its own (`make zdisk`): an
interpreter for Infocom's Z-machine, v1–v8, windowed, with a scrollback,
sound and pictures. It is not a port of David Griffith's Frotz — this tree
has no C toolchain — but an independent implementation of the Z-Machine
Standard 1.1 in 8086 assembly, named in the same tradition as `dfrotz`. The
whole story stays resident (a floppy seek costs ~400ms here, so paging would
mean minutes per turn), which is why it wants a 640KB machine and says so
plainly when a story will not fit. **No story file is committed to this
repository** — `tools/getstories.py` fetches fifteen freely-released ones
into `build/`, and `STORIES=` puts your own beside them.

**Microsoft Word 1.1A** ships separately too, on a document floppy of its own
(`make worddisk`): a reimplementation of Word for Windows 1.1a ("Opus") as a
native package — Draft and Page views, a two-row ruler, real `.DOC` files in
the Word for Windows 1.x/2.x binary format, RTF in and out, wildcard Search,
Sort, Renumber and Table of Contents. Its **Font menu is built from the
disk**: it lists whatever `SYSTEM/FONTS/` is carrying — ten families as shipped, from
Times to JetBrains Mono — and choosing one sets the whole document in it. The faces are set at fixed pitch for now — their
shapes, their height and their leading, but eight pixels a character. It is not a recompile: Opus is pcode
built against the Windows 2.x API, none of which exists here, so the UI
definition is mined from the Computer History Museum's source release and
every menu string is verbatim from it. The disk carries `WORD.O88` (one
file: its second segment is a part inside it), a generated `WELCOME.DOC` and
an empty `DOCS\`. **`all` does not
build it and no shipped disk grows a byte** — `make wordcheck` is the format
gate, which round-trips the `.DOC` through an independent host-side reader.

**Two more ship on disks of their own, and both are written in C** (below):
`make cworddisk` builds a second Word 1.1a that saves RTF, and `make
runcpmdisk` builds **RunCPM**, a CP/M 2.2 emulator in a window — a Z80 with
Digital Research's own command processor at the `A>` prompt, its drives kept
as folders on the floppy, and RunCPM's master disk in drive A so MBASIC, PIP,
SUBMIT, TE and Z80ASM run — with **CP/M games and applications beside it**:
LADDER, CATCHUM and PM, Nemesis and Dungeon Master, GAINA, WordStar 3.30 and
Turbo Pascal 3.01A, as much of it as each geometry holds. The everything set
(`make allapps`) carries RunCPM with its whole master disk as drive A, and the
live media (`make live`) carries the games and applications too.

**Hardware**

- **One binary drives three adapters**, picked at boot: VGA (640x480, 16
  colors), CGA, and the Hercules mono card.
- **Microsoft serial mouse** on COM1 or COM2 — both are probed, so the port
  the modem is usually on stays free — **and a PS/2 mouse** on machines that
  have somewhere to put one. Serial first, then PS/2; nothing is configured.
- **Sound** — PC speaker, AdLib/OPL2, and Sound Blaster.
- **Iomega Zip drives on the printer port** — the parallel Zip 100, Zip Plus
  and Zip 250, read and written as a drive on the desktop (`ZIP.DRV`, ticked
  on the Control Panel's Drivers page). Any printer port works, the IBM PC's
  output-only one included: an XT reads a disk four bits at a time through
  the status lines, and a bidirectional port is used a byte at a time.
- **8086 real mode throughout**, so everything from a 4.77MHz IBM PC/XT to a
  Pentium runs the same image.

## How

| piece         | how it works on an XT                                       |
|---------------|--------------------------------------------------------------|
| graphics      | VGA mode 12h, 640x480x16 planar, drawn directly by default (the real Mac drew directly too). Set/Reset + Bit Mask fills, XOR for drag outlines and menu highlights. **CGA and Hercules are the same binary**: the adapter is probed at boot, a 1bpp renderer takes over, and the live screen size is read at runtime rather than assumed — so anything that clips or anchors to an edge is right on all three. |
| multitasking  | round-robin off int 08h (PIT, 18.2Hz): chain to the BIOS tick, then save the register frame on the task stack, swap SP, and iret into the next ready task. 8 task slots, 384-byte stacks (sized against a measured 150-byte high-water mark). Pre-emptive by default; in cooperative mode the tick declines to switch and a task runs until it yields, sleeps or exits — with a ~1s watchdog so a runaway one can't take the machine with it. |
| mouse         | Microsoft serial mouse on **COM1 or COM2** (IRQ4 / IRQ3), 1200 baud 7N1, 3-byte packets — the period-correct XT mouse. The port is neither asked nor configured: both are probed for a UART, every one that answers is listened to at once, and the first to deliver a run of clean packets wins — so the other port stays free for the modem that is usually on it. QEMU emulates a mouse natively (`-chardev msmouse`); `make run MOUSEPORT=com2` puts it on the second port. |
| ...and a **PS/2 mouse** | the 8042's auxiliary port on IRQ12, probed **after** both serial ports and only above the XT — an 8088's keyboard is an 8255 and port 64h is not decoded there, so the whole module is behind the CPU tier and compiled out of the 128KB kernel entirely. Unlike a serial mouse this one *answers*: a reset it acknowledges with `FA AA` is a real probe, so there is no run threshold and the first packet settles it. Both mice can be live at once and the first complete packet wins, exactly as it does between two UARTs; the loser is switched off once. `make run MOUSEPORT=ps2` takes the serial ports away and leaves it the only pointing device on the machine. |
| cursor        | arrow with save-under, drawn by the mouse ISR itself when it's safe, deferred to the next unlock when a task holds the drawing lock. |
| keyboard      | BIOS int 16h, polled by the UI task. |
| font          | two answers, and the second is new. **System chrome** is the VGA ROM's own 8x8 cell, copied out via int 10h AX=1130h at boot — one glyph, one byte-aligned store, and the fast path every menu, title and dialog is priced against. **An application** can set type in a real typeface instead: `SYSTEM/FONTS/` on the system disk carries `.F88` faces, `apps/os88type.inc` composes a whole row of glyphs into a 1bpp band in the app's own RAM, and **one** kernel call puts the band on the screen. That split is the whole design — a proportional pen can never reach the 8x8 fast path, so lettering a 104-glyph line one glyph at a time would be 79ms of per-call *floor* on an XT before a pixel moved; composed and emitted once it is one floor, and measured it matches the 8x8 row it replaces. Glyph data, metrics, wrap and hit-testing live in the packages that want them, so the second and fifth face cost the kernel nothing. |
| disks         | BIOS int 13h, with retries — reads and writes share one routine, so the CHS math and the retry policy can't drift apart, and contiguous clusters coalesce into one transfer because a call costs roughly a disk revolution whatever it moves. Task switching pauses during a transfer (the tick still runs — the floppy motor needs it). FAT12 and FAT16, on floppies and on hard-disk partitions. |
| software      | `.o88` packages on plain FAT volumes — any PC, Mac or Linux box can read and write the disks, and so can os8088: apps create, replace, rename and delete files through the API, and the kernel validates every byte it reads off a disk before any of it becomes an address. A package is a flat binary assembled at `org 0` and loaded into a paragraph-aligned **claim off the heap**, which is **its own address space**, one segment per package — so there are no relocations of any kind, and `tools/os88pkg.py` is a validator rather than a generator. It calls the kernel through a fixed table of far-call cells at 0060:0010, and the kernel calls back through a three-byte dispatcher in the package's header. Several packages, or several copies of one, run at once. |
| concurrency   | one drawing mutex (`gfx_lock`); background tasks re-check visibility *under* the lock and then arm a clip region — their window's content rect less every window above it — so a covered window draws the part that shows instead of skipping the frame; ISRs run IF=0 throughout and never draw over a held lock. SPEC.md is the binding contract. |

The kernel is ~54KB of code and data, and 103KB all in — buffers, stacks,
the mount-time FAT snapshot and the boot-time code it later hands back.
`tools/kernsize.py` prints both for the build in front of you, and attributes
every byte to the module that emitted it, so prefer it to any figure written
down here. Kernel code is
near-model — CS = DS = `KERNEL_SEG` (0x0060) — with SS pointed at the task
stacks just above it, and no linker anywhere: NASM `-f bin` flat binaries only, which keeps Apple's
Mach-O-only toolchain out of the picture.

Only 8086 instructions are used, and `cpu 8086` at the top of kernel.asm
makes NASM enforce that: no `pusha`, no `push imm`, no shifts by an
immediate other than 1. The 8088 in a real XT is the same programming model
on a slower bus.

## Memory map

A ladder: every rung is the one below it plus its size, so there are no gaps
and only the sizes are real numbers.

| linear    | segment | contents                                          |
|-----------|---------|----------------------------------------------------|
| `0x00600` | `0060`  | kernel: code, data, .bss                           |
| derived   | —       | the mount-time FAT snapshot                        |
| derived   | —       | task stacks and disk buffers, then task 0's stack  |
| derived   | —       | the claim heap: everything else, handed out on demand — a package's region is a claim off the top of it, like any other |
| `0xA0000` | `A000`  | VGA planar framebuffer, 80 bytes per row           |

**The whole kernel — buffers and stacks included — is one span held to a
single budget**, and a build-time assertion says so. Nothing in the ladder
carries growth room: each rung is the measured size of what it holds, so the
heap starts wherever this build's kernel actually ends and moves when the
kernel does. There is no package pool — a 60KB reservation that every machine
paid for whether or not anything was loaded — and retiring it is what returned
that memory to the heap. `docs/KERNEL-MEMORY.md` is the standing account of what the budget is spent
on, and of the measured RAM floor. The heap is simply whatever int 12h
reports minus **91.0KB** — `tools/kernsize.py` prints that figure for the
build in front of you, and it moves whenever the kernel does, so prefer it to
any number written down here.

## Layout

```
SPEC.md              the binding module contracts (interfaces, layouts,
                     concurrency rules) - read this first
PERFORMANCE.md       the target machine - a 4.77MHz 8088, ~1000x slower than
                     the emulator you are testing on. Calibration numbers,
                     the standing redraw budget, and the visible defects
                     QEMU cannot show - read this second
docs/TESTING.md      WHICH TOOL to reach for and what each can test:
                     MartyPC first, then QEMU, then 86Box, then the 5150 for
                     anything with a disk in it
docs/MARTYPC-DEBUG.md a cycle-accurate 5150 with a debugger attached, and the
                     one boundary that matters - cycle accurate is NOT disk
                     accurate
docs/KERNEL-MEMORY.md what the kernel's byte budget is spent on, and the
                     measured RAM floor
docs/HERCULES-TESTING.md  testing on Hercules - MartyPC reads the card back
                     directly; on QEMU all four ways of getting it wrong
                     give a black image rather than an error
boot/boot.asm        512-byte boot sector: LBA->CHS, retrying reads. It
                     relocates itself, because the kernel lands where it runs
kernel/kernel.asm    constants, the memory ladder and its guards, boot
                     sequence, the API jump table, the %includes of every
                     module, size assertions
kernel/*.inc         34 modules. SPEC.md section 4 is the ownership table and
                     the authority on which one owns what - a copy of that
                     list here is a copy that goes stale. The load-bearing
                     ones: vga12 (planar primitives + the drawing lock),
                     softgfx (the software renderer and the 1bpp driver),
                     viddet (which adapter is fitted, and the live geometry),
                     sched (the PIT hook and the context switch), wm
                     (windows, z-order, damage rects), memory (the claim
                     heap), disk/diskw (int 13h, FAT read and write),
                     loader (package validation and launch), driver
                     (loadable drivers), assoc (file associations)
apps/os88api.inc     the package SDK: API offsets, header + icon macros
apps/<name>/         the fifteen shipped packages, one directory each. Each
                     one's design notes are its own SPEC.md section
drivers/<name>/      loadable drivers (.DRV): hard disk, sound, and the
                     serial debug monitor
tests/               every package that is NOT shipped - capability gates
                     and benchmarks. Built only by their own make targets
tools/os88pkg.py     package validator/stamper (.bin -> .o88)
tools/os88disk.py    FAT12 image builder (+ --verify, a structural fsck)
tools/kernsize.py    where the kernel's bytes went, per module, against the
                     budget guards
tools/checkdocs.py   the documentation gate that every `make` runs
tools/qmp.py         QMP client for scripted control of a test boot
tools/mouse.py       absolute mouse positioning over the QMP socket
```

## Software packages

**REDLINE** is the CPU and graphics performance lab: period-style hardware
facts, 25 fixed workloads, timing tables and comparison bars against a
measured 4.77 MHz MartyPC PC. `make redlinedisk` builds all four disk sizes;
Summary has framed panels and graphical bars; Detailed keeps the complete
inventory and timing report. Three-run averages, live graphics progress,
rotating wireframe/shaded 3D, Mandelbrot and nested moving objects exercise
three graphics tiers in a canvas that doubles in height when it fits.
VGA bars use color and share a highest-score-plus-5x scale; CGA/Hercules/VGA have measured
4.77 MHz references. R runs and S saves `REDLINE.TXT`. See [the research, CPU/MHz detection limits
and reproducible baseline](docs/REDLINE.md).

**PiXEL** is the image viewer and editor, laid out like a modern photo tool -
a toolbar, a tool column, the canvas, Navigator / Histogram / Image Info
panels and a status bar - on VGA, Hercules and CGA alike (SPEC.md
106, [the design record](docs/plans/PIXEL-PLAN.md)). It opens JPEG (baseline
and progressive, decoded straight to 1/2, 1/4 or 1/8 when memory or speed
asks), PNG, GIF (and plays an animated one), BMP, PCX, TGA, PNM, TIFF, ICO,
IFF/LBM, MacPaint and os8088's own PIX, dithering them to the desktop's 16
or 2 colours, and shows them full screen in more where the card has them -
256 on a VGA, 16 adaptive, the CGA's four and its 160x100x16. Prev/Next walk
the folder, with a slideshow. It edits - six tools, palette
and pixel operations, undo - and saves as BMP, PCX, GIF, PNG or PIX. Every
heavy decoder is a compressed part loaded only when a picture needs it, and
the whole thing is priced against a 4.77 MHz XT (SPEC.md 106.26 has the
numbers). `make pixeldisk` builds its floppy with a gallery of original
sample pictures; `make xt-pixel` / `make 386-pixel` boot it on 86Box.

**XTMP3** is an MP3 player that plays every song at the best quality the
machine and its sound card can keep up with, and says which quality that is
(SPEC.md 121, [the design record](docs/plans/XTMP3-PLAN.md), [how it was
built](docs/HOW-XTMP3-WAS-BUILT.md)). It wears the face of an 80s stereo
component: an LCD, two VU meters that never show stereo the output does not
have, a volume knob and a queue. A fast machine plays MPEG-1, 2 and 2.5
Layer III at the source's rate - 16-bit stereo on an SB16 - through an
integer decoder bit-exact to its Python model; a slower one steps down to
half or a quarter of the rate through the same decoder, then to table-driven
XT approximations. When nothing keeps up, it decodes the whole song to a WAV
on a hard disk first, finalises and checks it, and plays that, which is how
a 4.77 MHz 8088 plays MP3. `make xtmp3disk` builds its floppy with three
original demo songs; the 1.44MB and 1.2MB software disks, the 360KB music
disk and the live media carry it too.

Programs live on a **FAT12** software floppy (drive B:) — and, once os8088 is
installed on one, on a hard-disk partition. Either way it is an ordinary
volume that DOS, Windows, macOS and Linux can all mount, read and write.
os8088 reads and writes them too, and treats every byte on them as untrusted:
the boot sector's BPB is validated rule by rule before any number off it is
used, and files are read by walking their real FAT cluster chains, so a
`.o88` a host OS wrote back fragmented still loads. Files that aren't
packages list with a generic icon, or open in whatever program claims their
extension. The build:

```
apps/mines/mines.asm --nasm--> build/mines.bin    org 0, header baked in
build/mines.bin --os88pkg.py--> build/mines.o88   validated and stamped
build/*.o88 --tools/os88disk.py--> build/apps.img FAT12 floppy (and apps360.img)
```

A package is written against `apps/os88api.inc`: `OS88_HEADER 'NAME', entry`
emits the header, `OSAPI_*` constants name the kernel's jump-table entries
(gfx primitives, fonts, windows, files, sound, ticks, a PRNG), and
`OS88_IMAGE_END` seals the image with its size and loader-zeroed bss.

**There is no relocation of any kind**, and that is what lets several run at
once: a package is assembled once at `org 0` and loaded into a
paragraph-aligned claim off the heap, which becomes its own CS = DS. Nothing
in the image depends on where it landed, so `os88pkg.py` is a validator
rather than a generator. The ceiling on one package is 63.5KB — that is the
*segment* less what a 512-rounded size can hold in a word, not a pool; the
60KB pool it used to be allocated from was retired, and
deleting it is what returned 60KB to every machine and made a 128KB machine
viable at all.

At load time the kernel reads the file in, zeroes bss and calls the entry,
which registers a window and returns; from then on the program is
event-driven — its paint/key/click procs are called like any built-in
window's — and from one of those it can claim a single pre-empted worker task
of its own. Closing a package frees its claim, its task and its instance
slot.

### The Wire — the online software library

A desktop icon marked **Wire** opens a window listing every program the
project publishes, fetched over `ETHER.DRV` from **os8088.com** as plain
HTTP/1.0. Each entry has a picture cropped 1:1 out of a real screenshot, a
short description, and a recommended machine — 8088/8086, 286, 386 or 486+ —
that the filter row across the top sorts by. Two buttons: **Load Program**
runs it now, straight out of memory, without it ever touching a disk;
**Add to Disk...** writes it and any files that go with it to a floppy you
pick in the Standard File dialog.

That is the point of it. A networked XT with one 360KB drive reaches the whole
collection without a second disk, a host computer or a download.

A program that is a **folder tree** — RunCPM with its CP/M drive A — travels as
an **archive**, `<STEM>.WPK`: the whole tree in one compressed stream, so one
connection carries it instead of one per file, and each entry names its
folders so the machine makes them as it goes. On an archive the two buttons
keep their meanings and grow: **Load Program** mounts a RAM disk (or reuses
one), unpacks the tree onto it and starts the program from there, and **Add to
Disk...** writes the same tree onto the floppy you pick as a folder. Both need
nothing but `ETHER.DRV`; the first needs `RAMDISK.DRV` too, and greys with the
size it wants when the machine cannot fund the store. The site publishes
RunCPM as a core archive that fits beside RunCPM on a 640KB machine and its
remaining tools as a second one. SPEC.md §92.13 is the format, pinned by its
decoder, and §92.14 the run-from-RAM path, with the 640KB arithmetic.

`THEWIRE.O88` is 12KB and rides the **system** disk in `SYSTEM/`, on all four
geometries — the disk that already carries the network driver ought to carry
the program that turns it into software you do not have yet, and it rides
**no apps disk**, since the desktop icon launches it out of the disk the
machine booted from. With no card, or
no driver, the window opens anyway and says so, with the three lines that
would fix it and both buttons greyed; it never puts up an alert about a card
you do not have.

The catalog is 32 bytes of header and a 256-byte record per program, at fixed
offsets so the 8088 reads it with `mov` and never parses. `tools/os88wire.py`
packs it, verifies it and dumps it, and cuts a picture out of a PNG
screenshot; the site's own packer is an independent second writer of the same
bytes, and running `--verify` against what the site publishes is how the two
are kept honest. Everything off the wire is checked field by field before a
pixel of it is drawn — a catalog that does not pass leaves the window working
and says `Catalog not understood`.

SPEC.md §92 is the format and the contract; `docs/plans/completed/WIRE-PLAN.md` is why it
reads that way.

### WireFleet — Two PCs. Two fleets. One winner.

`WIREFLET.O88` is a two-player naval game over a null modem cable. Place or
auto-place five ships, ready both fleets, and take alternate shots. Dots,
crosses and sunk markers keep both grids readable in color or monochrome.
Chat shares the connection. A lost cable pauses the match; reconnecting the
same peers preserves ships, shots and an unanswered shot. Save each PC's own
`.WFL` file before closing, then load both files and connect to resume.

VGA has a color desktop window; CGA and Hercules have monochrome desktop
art, and CGA adds four-color fullscreen with `F` or `Alt+Enter`. Finite cues
follow the system's PC Speaker, AdLib or Sound Blaster route. `M` mutes.
Choose the free port in **Link** after the serial mouse is detected:
9600 baud, 8N1, no flow control.

`make wirefleetdisk` builds all four standalone disk sizes;
`make wirefleet-pair` opens two linked 86Box XTs. The
[build diary](docs/HOW-WIREFLEET-WAS-BUILT.md) records the design, generated
art, recovery protocol and acceptance results.

### WireGames — game rooms on your network

`WIREGAME.O88` lets networked machines find each other for the games that
already play over a null modem: WireBall, WireFleet, WireArena, Byteopoly and
Cuban Dominoes. One player makes a room, the others see it in the list and
join and press Ready, and the room's maker presses Start. The game then
opens on every machine and finds the others by itself. WireArena takes two to
four machines, the others two. Each machine needs its own copy of WireGames
and of the game. Cable play does not need WireGames.

![The WireGames lobby on an XT with VGA, in MartyPC](docs/wiregames/lobby-vga.png)

No server is needed: a room lives on the machine of the player who made it, and
the games talk directly to each other. *Server > Serve Rooms* keeps up to eight
rooms for other players, and `python3 tools/wiregames_server.py` keeps up to
sixteen on a PC, where it can also pass a two-player match between machines
that cannot reach each other. *Server > Connect to Address...* reaches a server
on another network. WireGames needs an Ethernet card that `ETHER.DRV` drives
and a network address. The parallel cable carries no datagrams, and
`kern_small` has no network driver. There is no encryption and no
authentication, so play with people you know, on a network you trust.

`make wiregamesdisk` builds the disks: one with everything at 1.44 MB, 1.2 MB
and 720 KB, and two at 360 KB, where Cuban Dominoes has a disk of its own. All
five games have played from a room on QEMU guests with `kern_big`, and WireFleet
with `kern_mega`. No real card, real router or physical XT has run a room match
yet, and no game has played through the Python server's relay. SPEC.md §155 is the contract
and the [build diary](docs/HOW-WIREGAMES-WAS-BUILT.md) records how it was made.

### WireChat — chat rooms on the wire

`WIRECHAT.O88` is a chat client: four public rooms (lobby, hardware,
development, games), private messages, a member list with each person's
status, a friends list, a search through what is on screen, and a status of
your own — Online, Away or Busy, and Away on its own after ten idle minutes. It
talks plain HTTP/1.0 over `ETHER.DRV` to one server at **os8088.com/chat/**, a
Cloudflare Durable Object in the website's repository, by **long poll**: the
server holds each request until there is something to say, so a message
arrives in about a second while an idle machine sends one request every fifty.
One socket at a time — a message sent while a poll is held closes the poll, and
the answer carries everything the poll would have.

The lobby is open and public, so the server moderates it, not the 8088: every
message and nick goes through a language scanner — LDNOOBW's lists in every
language they have, folded to ASCII, and WireChat's own lists of evasion
spellings and of the phrases of harassment and hate — and anything it misses
can be flagged. A message flagged from **two different addresses**, neither the
author's, is removed for everyone, and blocked or removed messages become
mutes that grow. Every rate is limited, and the server counts its own requests
against a daily budget, slowing every client down as it fills, so the chat
stays inside the Workers Free plan. A few nicks are owned. Joining as one
makes WireChat ask for that nick's code, which the server checks.

Type `@` and a nick to mention someone — `Tab` finishes the nick off the
member list — and they hear about it in whichever room they are in: the
server tells that one client (an `A` record, §113.2.4), which marks the room
with `@` and chirps. Every message carries its date as well as its time, so
the pane says where each day begins (`---- Tue Oct 20 ----`), in local time.

The window follows the screen: three panes on VGA and Hercules, the side panes
going as the window narrows, and a compact one-line message form on a CGA. On
a VGA or EGA it is drawn in **colour** (§113.5.2) — red unread badges, nicks
in their own colours, the view in blue, a yellow header on a message that
names you, and two lamps in the status bar for the link and for activity —
and on CGA and Hercules it is the mono window it always was. Every row is
drawn through a cache of what is already on the glass (§113.5.1), so a message
arriving draws a few rows rather than the panes. The
nick (and its code, if it has one), the friends and the notification switch live in `WIRECHAT.CFG` beside
the program. It is on every apps disk but the 360KB one, where it rides the
network disk. SPEC.md §113 is the protocol and the contract.

### A package can also be written in C

The OS itself is assembly and stays that way. But a **package** can be written
in C, and several are — the Commodore 64 and the Weave family among them, plus
the applications described here. The first is `apps/cword` — a second reimplementation of **Microsoft Word
1.1a**, in C this time, with the same nine-menu bar, ribbon, ruler and status
line as `apps/word` and RTF as its file format. It has both of the product's
views — Draft, which wraps to the window, and Page, which wraps to the sheet —
and its **Font box lists the typefaces on the system disk** and sets the
document in the one you pick, proportional metrics and all.

It does not fit in one segment, and that is the interesting part. A package's
image and bss share 63.5KB and that ceiling IS the segment; C costs two to three
times the image of hand assembly for the same work. So a good deal of it lives
in its overlay, a second segment carried INSIDE `CWORD.O88` as a part and
read into a heap claim at launch, right behind the program (SPEC.md 73.14.2) —
the split falling exactly between what a keystroke touches and
what a menu command touches. When the typefaces went in, that line is what
moved: the resident half got *smaller* while the program grew a view and a text
engine.

The second C package is `apps/runcpm` — a reimplementation of
[RunCPM](https://github.com/MockbaTheBorg/RunCPM) 6.9 (Marcelo Dantas /
Mockba the Borg, MIT), a **CP/M 2.2 emulator in a window**: a Z80 written in
8086 assembly running in a 64KB claim of its own, the BDOS and BIOS in C, CP/M
drives as folders on the floppy (`A\0`, `A\1`, `B\0`…), Digital Research's
own CCP at the `A>` prompt, and an 80×25 terminal drawn damage-only through a
glass shadow — one composed row band per changed row, so a keystroke's echo is
one drawing call. It passes ZEXDOC, the Z80 instruction exerciser, from the
prompt (`make rczex`), and MBASIC, TE, PIP, SUBMIT and Z80ASM off RunCPM's
master disk run on it. It is the port that gave the kernel its wake event —
the emulator runs on the UI task in bounded slices and never blocks, so a
program waiting for a key costs nothing — and it too spills into a second
segment, split by frequency: what a record, a console byte or a keystroke
touches stays resident, and the per-command half of the disk layer goes out
- into a part of `RUNCPM.O88` itself, with DRI's CCP inside it, so the program
is one file (SPEC.md 74.3.1). `tools/getruncpm.py` takes the CCP and the master disk at a pinned
commit out of a committed cache zip (`apps/runcpm/cache/`) and `make runcpmdisk` builds the
four floppies from them (the 360KB one curated to the programs and texts,
with a `LEFT-OFF.TXT` naming what it leaves off).

**And there is software to run on it.** `tools/getcpmsw.py` fetches CP/M
games and applications from the public RunCPM software collection — every
file pinned by id, SHA-256 and size and read out of that same committed zip
rather than off Google Drive a file at a time, the collection's own
`<DRIVE>/<USER>` coordinates kept — and each floppy takes what it holds, an
area whole or not at all, every one of them a **user area of drive A** so
that the emulator's own icon stays on the first screen of the Disk window:

| disk | machine | CP/M software |
|---|---|---|
| `build/runcpm.img` (1.44MB) | `make 386-runcpm` — 386DX/25 | **all of it**, in drive A's user areas: `USER 5` LADDER, CATCHUM, PM · `USER 6` Nemesis, Dungeon Master, Castle · `USER 7` GAINA · `USER 8` Turbo Pascal 3.01A · `USER 9` WordStar 3.30 — beside 59 files of the master disk |
| `build/runcpm120.img` (1.2MB) | no 86Box machine yet — `make run-120 RUNAPPS120=build/runcpm120.img` | **four of the five**: `USER 5` · `USER 6` · `USER 7` · `USER 8` Turbo Pascal — WordStar comes off, being the largest area, so that the master disk keeps its programs — beside 63 files of it, which is more than the 1.44MB disk holds |
| `build/runcpm720.img` (720KB) | `make 286-runcpm` — 286 at 12.5MHz | `USER 5`, the arcade games, beside 70 files of the master disk |
| `build/runcpm360.img` (360KB) | `make xt-runcpm` — 4.77MHz XT | no room for games: the master disk's programs and texts, and a `GAMES.TXT` saying where they are |

Two things a session needs to know, both on the disk in `GAMES.TXT`. **Tell
the games they are on a `10) Heathkit/Zenith H19 (ANSI)` terminal**, not the
VT-100 entry — LADDER's and CATCHUM's VT-100 setting emits ANSI coordinates
biased by 32, which a real VT-100 wraps just as ours does (checked against
upstream RunCPM through a VT-100 model). And **the machine is the play
speed**: nothing throttles the emulated Z80 — upstream has no limiter either
— so an arcade game is unplayably fast under QEMU on a modern host and runs
at period speed on the three 86Box machines above. Zork, Hitchhiker and
Colossal Cave are not there and cannot be: their data files are 76KB, 113KB
and 68KB, and this port opens a file whole through a 16-bit count.

The third is `apps/paccman` — **PaccMan**, a port of Andre Weissflog's
[`pacman.c`](https://github.com/floooh/pacman.c) (MIT), the arcade-faithful
C99 Pac-Man, and a *second* Pac-Man beside the hand-written assembly one in
`GAMES/`. It is the Namco cabinet's own screen: a 28×36-tile, 224×288 vertical
field held exactly as the arcade board holds it, the real tile, sprite and
colour ROM tables, the four ghosts with the *Pac-Man Dossier*'s scatter/chase
schedule and house dot counters, the CHARACTER / NICKNAME reveal on the
attract screen, and the arcade's three-voice sound reduced to the one PC
speaker with the reduction stated rather than hidden. It shares nothing with
the other Pac-Man — not a file, a name, an image, a target or a vm directory —
because the next person to touch either would otherwise silently get the
other.

It exists to answer a question, and the answer is on the glass. The ask was
*"maybe this port is more performant on XTs"*: C plus one kernel call that
sends a whole composed band down as four bitplanes, against assembly that
sends packed pixels through the planar decoder. `tests/paccman.py` runs the
same bracket over both ports on the same emulated 4.77 MHz 8088 and prints
them side by side, each on a frame it actually DREW — **2.18 fps against the
assembly port's 4.14 on VGA** — so no, it is not, and the row prints that
either way. The band bench says why: the one call really is 6.6× faster than
the fallback, and the repack that feeds it costs six times what the call
saves. What PaccMan *does* keep, on VGA, is arcade *time* — a slow frame
carries two OS ticks of game rather than one, so it runs at 24% of arcade
speed where the assembly port runs at 23% while drawing twice as often. On
CGA and Hercules it keeps nothing: the assembly port is at its 18.2 Hz
deadline there and asleep.

The fourth is `apps/lemmings` — **Lemmings** (DMA Design / Psygnosis, 1991),
all 120 levels of the DOS original rebuilt from its own data files: the
eighteen actions and eight skills transliterated from Eric Langedijk's
[Lemmix](https://github.com/ericlangedijk/Lemmix) ORIG mechanics (bugs and
glitches included, and held frame by frame against a second reading written
from [lemmings_3ds](https://github.com/esoteric-programmer/lemmings_3ds)),
the skill panel, minimap and status line, and the original's 640x350 preview
and results screens in a second video mode inside the same exclusive bracket.
VGA plays in mode 0Dh with the terrain scrolled by the CRTC and the panel held
under a line compare; CGA and Hercules get a shadow backend. The 26 data
files are **fetched and never committed** (`tools/getlemmings.py`, pinned by
SHA-256) and `tools/os88lem.py` converts them on the host into band files the
8088 reads without decoding a bit; `make lemmingsdisk` builds four
geometries, the 360KB one carrying two graphic sets and 53 levels and a
`LEVELS.TXT` saying which. It ships on the XT at what the XT measures: about
four game frames a second on a quiet level and under one with sixty lemmings
out, every clock in the game slowing with it so no level gets harder
(SPEC.md §116.7.4). `make xt-lemmings` and `make 386-lemmings` boot it in
86Box; `apps/lemmings/README.TXT` carries the full credits. **It is a
developer's build and stays one** (`apps/RETIRED.txt`, kind `local`): the
data is DMA Design's, so no release image, everything-set floppy or live
medium redistributes it - build it from your own tree.

**2BASIC** (`apps/2basic/`, `2BASIC.O88` and `2BRES.O88`) is a BASIC
interpreter contributed by techdistractions
([upstream](https://github.com/techdistractions/2basic)): numbered programs,
graphics, a custom form with controls, message and input boxes, PC-speaker and
AdLib sound, and named resource packs, which 2BRES edits. `make 2basicdisk`
builds its B: disk in all four geometries - examples, three games and upstream's
acceptance tests - and the live media carries the same tree in `2BASIC\`.
SPEC.md §132 records the port to this kernel's ABI.

**Breadboard XT** (`apps/breadxt/`, `BREADXT.O88`) is an original native
breadboard editor and educational circuit simulator written in C. Place real
pins and wires, calculate DC/LED and four-state HC logic, then explore RC
charging and an editable pin-level NE555 flasher with two voltage traces.
Projects save as `.BBX`; eight examples and model/tutorial notes accompany the
package. Its models are bounded educational approximations, with exactly one
4.5–6 V supply and a 30 mA branch-current envelope. `make breadxtdisk` builds
all four software-disk geometries; `make breadxtbundle` builds a local WPK.
The [developer notes](docs/breadxt/DEVELOPER.md) record checked behavior, linked
memory costs and the status of target validation; [the diary](docs/HOW-BREADXT-WAS-BUILT.md)
records the implementation and independent review repairs. No external source
or network service is needed by the guest or to rebuild its examples.

**Christmas Tree Decorator** (`apps/xmastree/`, `XMASTREE.O88`) is an original
cozy decorating game written in C. Choose one of sixteen rooms and one of
sixteen trees, then decorate the whole room yourself - lights, garlands,
ornaments and a topper on the tree, stockings, wreaths, rugs, candles, gifts and
a cat around it - light the fire, let it snow, listen to the Holiday Radio and
keep four scenes. The art is indexed 16-colour and black-and-white pictures in
indexed packs (`XM*.XPK`) beside the program, so a small floppy can split them:
`make xmastreedisk` builds the 1.44MB and 1.2MB disks with everything on one
floppy, a 720KB program disk with a rooms disk, and a four-disk 360KB set, each
named by what it holds. `tools/os88xmdisk.py` is the plan and prints the
measured fit of every disk; `make xmastreebundle` builds a local WPK. See
[the user guide](docs/XMASTREE-GUIDE.md).

The compiler is [SmallerC](https://github.com/alexfru/SmallerC) (2-clause
BSD), pinned to one commit and **fetched rather than vendored** — it is not in
this repository, `tools/setup-cc.sh` builds it into the gitignored `build/cc`,
and nothing in `make` depends on it. It was chosen because it emits **NASM
source**, so the output drops into the existing `nasm -f bin` pipeline and
there is still no linker anywhere in the tree.

`tools/cc8086.py` stands between the compiler and the assembler. It lowers the
seven 80186/80386 forms SmallerC emits into 8086 instructions — differentially
tested against a real x86 under QEMU, 428 cases — and **refuses four
constructs outright**, because each is silently wrong here rather than merely
unsupported:

- **the address of a local.** `SS` is not `DS` in this OS, so `&x` on an
  automatic is a stack offset that every later dereference resolves through
  the package's own segment. Every addressable object must be `static`.
- **string instructions.** They address `ES:DI` and `ES` is the kernel's
  segment, so a compiler-emitted `rep movsb` writes into the kernel. This also
  rules out struct assignment, struct arguments and struct returns by value,
  which is how the compiler implements them.
- **`long`, `float`, `double`, bit-fields and anonymous unions.** There is no
  32-bit integer in 16-bit mode; `float` is worse than absent, because it
  compiles and is silently two bytes wide.
- **stack frames over 96 bytes.** The UI task's whole stack is 1,024 bytes and
  a background task's is 256.

The 63.5KB per-package ceiling is unchanged and C reaches it two to four times
sooner, so a C package is a small package. Everything else — the header, the
loader, the disk format, the 63.5KB check — cannot tell a C package from an
assembly one, which is the test of whether it was done right.
**[docs/C-TOOLCHAIN.md](docs/C-TOOLCHAIN.md)** is the guide;
[SPEC.md](SPEC.md) §73 is the contract.

**Porting something else the same way is a skill.** The CWORD port took four
sessions of finding out what the toolchain, the 60KB segment and a 4.77 MHz
8088 would and would not allow, and everything it learned is written down in
[`.claude/skills/port-to-os8088/`](.claude/skills/port-to-os8088/) as a
Claude Code skill. Type `/port-to-os8088` in a session on this repo, point it
at the original program's source — it offers to scan the directories next to
this one for repositories, or to clone a list you give it — and it scouts the
source and this tree with a team of agents, drafts a plan, asks you only the
questions that are yours to answer (the name, a scope cut, which of two file
formats), then builds the port one wave at a time, each wave reviewed,
verified on QEMU and committed, and opens the pull request. It runs on Opus 5
or Fable 5. **[CONTRIBUTING.md](CONTRIBUTING.md#porting-a-program-with-the-agent)**
says how to use it, and `LESSONS.md` inside the skill is worth reading on its
own even if you never run it: it is the list of everything that assembles
cleanly and runs wrong when C meets this machine.

## Four geometries of everything

| image                  | geometry                 | for                             |
|------------------------|--------------------------|---------------------------------|
| `build/os8088.img`     | 1.44MB, 18 spt, 2 heads  | QEMU boot floppy (A:)           |
| `build/os8088-120.img` | 1.2MB, 15 spt, 2 heads   | 5.25" HD boot floppy — an AT-class machine with no 3.5" drive |
| `build/os8088-720.img` | 720KB, 9 spt, 2 heads    | 3.5" DD / USB floppy / Gotek    |
| `build/os8088-360.img` | 360KB, 9 spt, 2 heads    | 86Box / real XT boot floppy     |
| `build/apps.img`       | 1.44MB FAT12             | QEMU software floppy (B:)       |
| `build/apps120.img`    | 1.2MB FAT12              | 5.25" HD software floppy        |
| `build/apps720.img`    | 720KB FAT12              | 3.5" DD software floppy         |
| `build/apps360.img`    | 360KB FAT12              | 86Box / real XT software floppy |
| `build/media360.img`   | 360KB FAT12              | 360KB media floppy — the shipped module, which the 360KB apps disk has no room for. It exists at that geometry **alone**: every other apps disk, the 1.2MB one included, carries `BEVERLY.MOD` in `MEDIA/` itself |
| `build/mega*.img`      | 1.44MB / 1.2MB           | **kern_mega**, the protected-mode system for a 286 or later with 1MB or more (`make mega`, released in `286-PLUS/`): `mega.img`/`mega120.img` boot it, `megaapps*.img` is its software disk - the programs built for it, Word and the video player among them - and `megaxtmp3*.img` and `megawin16*.img` carry one program each |
| `build/zork*.img`      | 1.44MB / 720KB / 1.2MB / 360KB | Frotz story floppies (`make zdisk`). The 1.2MB one is the only list here that is a cut rather than a fill — the 1.44MB story set alone overruns it, so `ADVENT5.Z5` and `905.Z5` come off and nine of the eleven stay |
| `build/word*.img`      | 1.44MB / 720KB / 1.2MB / 360KB | Microsoft Word floppies (`make worddisk`) |
| `build/wiregame*.img`, `build/wiregamd360.img` | 1.44MB / 720KB / 1.2MB / 360KB x2 | [WireGames](docs/HOW-WIREGAMES-WAS-BUILT.md), the lobby with WireBall, WireFleet, WireArena, Byteopoly and Cuban Dominoes. At 360KB Dominoes is on `wiregamd360.img`, with a second copy of the lobby (`make wiregamesdisk`) |
| `build/prism*.img` | 1.44MB / 720KB / 1.2MB / 360KB | [Prism](docs/HOW-PRISM-WAS-BUILT.md), 30 graphics studies for XT and later. Run `make prismdisk` and open `PRISM.O88` on B: |
| `build/scribe*.img`    | 1.44MB / 720KB / 1.2MB / 360KB | Scribe, the fork of Word: one parted package + its welcome documents (`make scribedisk`) |
| `build/cword*.img`     | 1.44MB / 720KB / 1.2MB / 360KB | Word in C: one package, its overlay a part of it, and `WELCOME.RTF` (`make cworddisk`) |
| `build/2basic*.img`    | 1.44MB / 720KB / 1.2MB / 360KB | 2BASIC and 2BRES, with `EXAMPLES`, `GAMES`, `TESTS` and `TOOLS` laid out as upstream's B: disk (`make 2basicdisk`) |
| `build/breadxt*.img`   | 1.44MB / 720KB / 1.2MB / 360KB | Breadboard XT: one native package with its overlay inside, eight editable BBX circuits and tutorial/model help (`make breadxtdisk`) |
| `build/xmastree*.img`  | 1.44MB / 1.2MB / 720KB x2 / 360KB x4 | Christmas Tree Decorator: one disk with everything at 1.44MB and 1.2MB, a program disk plus a rooms disk at 720KB, four named disks at 360KB; every room and tree is on some disk of every set (`make xmastreedisk`) |
| `build/runcpm*.img`    | 1.44MB / 720KB / 1.2MB / 360KB | RunCPM, package (its module and the CCP inside it) + CP/M drive A + the games and applications each holds (`make runcpmdisk`). What drive A carries is chosen per geometry at build time, so the 1.2MB disk fills itself and names what it left off in its own `LEFT-OFF.TXT` |
| `build/paccman*.img`   | 1.44MB / 720KB / 1.2MB / 360KB | PaccMan, the C Pac-Man: the package and its README, no overlay (`make paccmandisk`) |
| `build/c64*.img`       | 1.44MB / 720KB / 1.2MB / 360KB | Commodore 64: one package (the ROMs and its overlay are parts of `C64.O88`) + `README.TXT` + `COPYING` (`make c64disk`) |
| `build/apple2*.img`    | 1.44MB / 720KB / 1.2MB / 360KB | Apple II Plus, package + `WELCOME.BAS` + `README.TXT` + `COPYING` in one `APPLE2/` folder (`make apple2disk`). The Apple II+ ROMs and the overlay are inside the package as parts; the ROMs are fetched at a pin, never committed |
| `build/weave*.img`     | 1.44MB / 720KB / 1.2MB / 360KB | Weave: the runtime and its two modules, the demo bundles, LOOM, the demo sources and `CATALOG.TXT` (`make weavedisk`) |
| `build/loom*.img`      | 1.44MB / 720KB / 1.2MB / 360KB | the Weave IDE's own disk, with the demo sources flat (`make loomdisk`) |
| `build/apps-all-N.img`   | 1.44MB FAT12, a set    | every program, on as many floppies as it takes — every on-demand disk above except Scribe's (`make allapps`). `build/apps-all.list` names them; `CONTENTS.TXT` on each disk maps the set |
| `build/apps-all-120-N.img` | 1.2MB FAT12, a set   | the same set for the 5.25" HD machine. There is no 720KB or 360KB set |

The boot sector takes its geometry from `-DSPT` / `-DHEADS` at assembly
time and reads exactly as many sectors as the measured kernel occupies.
A 1.44MB drive postdates the 8086 by years, so period hardware gets the
360KB build.

**No binary is committed to this repository.** `build/` is gitignored
outright — the nine images, the kernel, the boot sectors, the drivers and
every package are products of `make`, which needs only `nasm` and `python3`
3.11 or newer.
For a floppy you can boot without a toolchain, take a
[release](https://github.com/jggonz/os8088/releases) or
[os8088.com](https://os8088.com); the build is deterministic
(`tools/os88disk.py` pins the volume serial and every FAT timestamp), so a
released image rebuilds from its own sources byte for byte.

720KB is the one in between, and it is the same sector at both ends: 9
sectors and 2 heads like the 360KB disk, on 80 cylinders instead of 40,
and the boot sector derives its cylinder from the LBA rather than counting
them — so the two share `build/boot360.bin` and only the BPB differs. It is
there for the machines that can take neither of the others: an XT or AT
fitted with a 3.5" DD drive, and every USB floppy drive and Gotek made,
which read 720KB and 1.44MB and nothing 5.25" at all.

1.2MB is that argument from the 5.25" side: an AT-class machine — a 286 or
later, or a late XT with an HD controller — whose only drive is 5.25" reads
neither 3.5" disk. It *can* boot the 360KB one, because a 1.2MB drive reads
360KB media, and that is what it had to do; it then got 354 clusters of
software in a drive with 2,371, and had to swap the media disk in for
`BEVERLY.MOD`. The 1.2MB pair carries the full 1.44MB payload instead, and so
does every application floppy: the on-demand disks above are built in
this geometry too, and so is the everything disk.

Its clusters are 512 bytes like the 1.44MB disk's rather than 1,024 like the
two DD disks', so it has 2,371 of them — 1,185KB against 1,423KB — and that
ratio, not the raw one, is what each disk is measured against. Word,
Scribe, cword, PaccMan, the C64, the Apple II+, Weave, LOOM and Prism
are small enough that every geometry carries the identical payload. Three are not, and each answers it in its own
way: the **story disk** is a straight cut, because the 1.44MB story list alone
is 2,519 clusters and two titles have to come off; the **RunCPM disk** drops
its largest CP/M software area so that the master disk keeps its programs, and
ends up with more of that disk than the 1.44MB one holds; the **everything
disk** re-prices RunCPM's drive A automatically and fills what is left. Only
the first is a hand-written list. It is
also the safer disk to write: a 1.2MB drive's head is narrower than a 360KB
drive's, so a 360KB disk written in one is often unreadable in a real 360KB
drive afterwards — and the OS writes its settings to the boot disk. It is the
one geometry with a boot sector of its own (`build/boot120.bin`), 15 sectors
being a different track shape. **It is not for the 5150**: a 1.2MB drive wants
a 500 kbps controller, which is the AT's, so period XT hardware still takes
the 360KB pair.

## Emulators

`make run` boots QEMU with `-chardev msmouse,id=m0 -serial chardev:m0` —
grab the guest pointer and the arrow follows.

`make run-640` boots the same QEMU as a maxed-out 640KB machine.
QEMU/SeaBIOS cannot actually run with less than 1MB of guest RAM, but
conventional memory tops out at 640K regardless of installed RAM, so
`-m 1M` makes int 12h — the only way the OS learns the memory size —
report a full conventional memory map, same as a fully populated XT.
(SeaBIOS reserves 1KB at the top for its EBDA, so the OS sees 639K;
86Box's XT BIOS has no EBDA and reports a true 640K.)

`make xt` boots the 360KB image on an emulated IBM PC/XT in 86Box
(`vm/xt/86box.cfg`): 8088 @ 4.77MHz, 256KB RAM, an Oak OTI-067 8-bit ISA
VGA card, and a Microsoft serial mouse on COM1. VGA arrived in 1987, nine
years after the 8086, but ISA VGA cards did work in XTs — a legitimate if
fancy period configuration. Expect the real 4.77MHz experience: repaints
you can watch. `make xt-640` boots the same setup with a full 640KB of
RAM (`vm/xt640/86box.cfg`) — on the 1986 XT board revision (`ibmxt86`),
because the original 1982 planar maxes out at 256KB and 86Box silently
clamps `mem_size` back to the board's limit. `make xt-mfm` is that machine
with a **20MB MFM hard disk** (`vm/xt-mfm/86box.cfg`): an ST-225 on IBM's
Fixed Disk Adapter, whose option ROM is the int 13h the kernel's hard-disk
driver calls (SPEC.md 52.1). The image, `build/mfm20.img`, is created blank
and kept between runs; partition and format it from Control Panel → Drivers
→ Hard Drive → Format, and from then on it is C: — the machine to install
to (SPEC.md 52.10) and to hibernate on (SPEC.md 87) at a real 4.77MHz.

`make xt-cga`, `make xt-hercules` and `make xt-ega` are the same 256KB XT
with the other three adapters os8088 supports (`vm/xt-cga`,
`vm/xt-hercules`, `vm/xt-ega`) — CGA, the Hercules mono card of 1982, and the
IBM EGA at 640x350 (SPEC.md §39.24). **These three are the only way to
exercise the adapter detection probe at all**: QEMU has no Hercules and no
EGA card, so `make test VIDEO=cga` and `make test VIDEO=ega` drive those
geometries but never the code that works out which card is fitted. A drawing change is not checked on 1bpp until it has been
looked at here — grey rounds to black on both, so a greyed-out menu item is
a checkerboard rather than a pale one.

The other end of the range: `make 286`, `make 386sx`, `make 386`, `make 486`
and `make pentium` boot the 1.44MB image on AT-class 86Box machines — an AMI
286 clone board at 12.5MHz with 1MB (`vm/286`), a Shuttle HOT-304 386SX at
16MHz with 2MB (`vm/386sx`), a Micronics 386DX at 25MHz with 2MB
(`vm/386dx`), an AMI SiS-471 486DX2 at 66MHz with 8MB (`vm/486`) and an ASUS
430FX Pentium P54C at 133MHz with 16MB (`vm/pentium`) — all with the same
OTI-067 VGA and serial mouse, and the last two with a Sound Blaster 16.
os8088 is 8086 code in real mode, so every one of them runs it verbatim, just
faster; the extra megabytes stay invisible, because int 12h still answers
640K and the OS never leaves real mode. That is what the fast end is *for*:
everything sized while looking at a 4.77MHz 8088 — typematic deadlines, the
tracker's ring refill, Arkanoid's frame pacing — also has to behave on a
machine two orders of magnitude quicker, which QEMU's untimed execution
cannot answer either. (Not `ibmat` for the 286: 86Box caps the real 5170
planar at 512KB, the same silent clamp as the XT. Nor a bare `pentium`:
that is not a family name, and 86Box quietly falls back to a 75MHz P54C, so
a config claiming a P133 boots a P75. And unlike an XT, these machines have a
CMOS — on the first launch the BIOS stops at its setup screen, and picking
"EXIT FOR BOOT" once writes `vm/<machine>/nvr/`.)

`make xt-sound`, `make xt-sound-1.44`, `make 286-sound` and `make 386-sound`
add a sound card to four of the machines above. The first XT has a Sound
Blaster 2.0 (`vm/xt-sound`); the 1.44MB variant has a Sound Blaster 1.0 and
mounts disk 1 of the everything set, `build/apps-all-1.img`, in B:
(`vm/xt-sound-1.44`; the other disks swap in from 86Box's floppy menu),
putting every application on the same 4.77MHz machine. The 286 and 386 use an SB16
(`vm/286-sound`, `vm/386-sound`). `make test ADLIB=1` and `SB16=1` give the
driver a card to attach to under QEMU, but only these give it one on a
machine whose bus and clock are period-correct — and pacing a stream is the
one thing that means nothing anywhere else.

All targets, at a glance:

| target | machine | CPU | RAM | video | sound |
|---|---|---|---|---|---|
| `xt` | IBM PC/XT | 8088 @ 4.77MHz | 256KB | OTI-067 VGA | — |
| `xt-640` | XT, 1986 board | 8088 @ 4.77MHz | 640KB | OTI-067 VGA | — |
| `xt-mfm` | XT, 1986 board + 20MB ST-225 on a Xebec MFM controller | 8088 @ 4.77MHz | 640KB | OTI-067 VGA | — |
| `xt-cga` | IBM PC/XT | 8088 @ 4.77MHz | 256KB | CGA | — |
| `xt-hercules` | IBM PC/XT | 8088 @ 4.77MHz | 256KB | Hercules | — |
| `xt-ega` | IBM PC/XT | 8088 @ 4.77MHz | 256KB | IBM EGA (640x350) | — |
| `xt-sound` | XT, 1986 board | 8088 @ 4.77MHz | 640KB | OTI-067 VGA | Sound Blaster 2.0 |
| `xt-sound-1.44` | XT, 1986 board | 8088 @ 4.77MHz | 640KB | OTI-067 VGA | Sound Blaster 1.0 |
| `xt-wire` | XT, 1986 board + Novell NE1000 | 8088 @ 4.77MHz | 640KB | OTI-067 VGA | Sound Blaster 2.0 |
| `286` | AMI 286 clone | 286 @ 12.5MHz | 1MB | OTI-067 VGA | — |
| `286-525` | AMI 286 clone, two 1.2MB **5.25"** drives | 286 @ 12.5MHz | 1MB | OTI-067 VGA | — |
| `286-sound` | AMI 286 clone | 286 @ 12.5MHz | 1MB | OTI-067 VGA | Sound Blaster 16 |
| `386sx` | Shuttle HOT-304 | 386SX @ 16MHz | 2MB | OTI-067 VGA | — |
| `386` | Micronics 386 | 386DX @ 25MHz | 2MB | OTI-067 VGA | — |
| `386-sound` | Micronics 386 | 386DX @ 25MHz | 2MB | OTI-067 VGA | Sound Blaster 16 |
| `486` | AMI SiS 471 | 486DX2 @ 66MHz | 8MB | OTI-067 VGA | Sound Blaster 16 |
| `pentium` | ASUS P/I-P55TP4XE | Pentium P54C @ 133MHz | 16MB | OTI-067 VGA | Sound Blaster 16 |
| `xt-multimon` | XT, 1986 board | 8088 @ 4.77MHz | 640KB | CGA **and** Hercules | — |
| `xt-z` | XT, 1986 board | 8088 @ 4.77MHz | 640KB | OTI-067 VGA | Sound Blaster 2.0 |
| `386-z` | Micronics 386 | 386DX @ 25MHz | 2MB | OTI-067 VGA | Sound Blaster 16 |
| `xt-word` | XT, 1986 board | 8088 @ 4.77MHz | 640KB | OTI-067 VGA | — |
| `386-word` | Micronics 386 | 386DX @ 25MHz | 2MB | OTI-067 VGA | — |
| `386-c-word` | Micronics 386 | 386DX @ 25MHz | 2MB | OTI-067 VGA | — |
| `xt-runcpm` | XT, 1986 board | 8088 @ 4.77MHz | 640KB | OTI-067 VGA | — |
| `286-runcpm` | AMI 286 clone | 286 @ 12.5MHz | 1MB | OTI-067 VGA | — |
| `386-runcpm` | Micronics 386 | 386DX @ 25MHz | 2MB | OTI-067 VGA | — |
| `xt-c64` | XT, 1986 board | 8088 @ 4.77MHz | 640KB | OTI-067 VGA | — |
| `286-c64` | AMI 286 clone | 286 @ 12.5MHz | 1MB | OTI-067 VGA | — |
| `386-c64` | Micronics 386 | 386DX @ 25MHz | 2MB | OTI-067 VGA | — |
| `xt-apple2` | XT, 1986 board | 8088 @ 4.77MHz | 640KB | OTI-067 VGA | — |
| `286-apple2` | AMI 286 clone | 286 @ 12.5MHz | 1MB | OTI-067 VGA | — |
| `386-apple2` | Micronics 386 | 386DX @ 25MHz | 2MB | OTI-067 VGA | — |
| `xt-weave` | XT, 1986 board | 8088 @ 4.77MHz | 640KB | OTI-067 VGA | — |
| `386-weave` | Micronics 386 | 386DX @ 25MHz | 2MB | OTI-067 VGA | — |
| `xt-weave-256` | IBM PC/XT | 8088 @ 4.77MHz | **256KB** | OTI-067 VGA | — |
| `286-525-z` | AMI 286 clone, two 1.2MB **5.25"** drives | 286 @ 12.5MHz | 1MB | OTI-067 VGA | — |
| `286-525-word` | " | 286 @ 12.5MHz | 1MB | OTI-067 VGA | — |
| `286-525-cword` | " | 286 @ 12.5MHz | 1MB | OTI-067 VGA | — |
| `286-525-runcpm` | " | 286 @ 12.5MHz | 1MB | OTI-067 VGA | — |
| `286-525-c64` | " | 286 @ 12.5MHz | 1MB | OTI-067 VGA | — |
| `286-525-weave` | " | 286 @ 12.5MHz | 1MB | OTI-067 VGA | — |
| `286-525-loom` | " | 286 @ 12.5MHz | 1MB | OTI-067 VGA | — |
| `286-525-all` | " | 286 @ 12.5MHz | 1MB | OTI-067 VGA | — |

The XT-class machines boot the 360KB system disk; most pair it with the 360KB
apps disk, while `xt-sound-1.44` mounts the everything disk in a 1.44MB B:
drive. The AT-class machines boot the 1.44MB pair — all but the
`286-525` family, which is the same AMI 286 fitted with two **5.25" HD**
drives and boots the 1.2MB pair. Those are the only profiles here with those
drives, so they are the only place that geometry runs on period hardware.

`286-525` itself carries the apps floppy; the eight `286-525-*` machines swap
B: for an application disk, the way `xt-z`, `386-word` and `386-c64` do at
their geometries. There is **one** machine class here rather than the three
RunCPM and the C64 have, and that is the geometry's doing: a 1.2MB drive needs
a 500 kbps controller, which is the AT's, so no XT can read one of these disks
at all. `286-525-loom` and `286-525-all` are the first machines their disks
have had at any geometry — LOOM has always been reached through the Weave
disk that carries it, and the everything disk only ever rode `xt-sound-1.44`.

`xt-multimon` is the **two-card** XT — a CGA and a Hercules, a monitor window
each — and the only 86Box machine that can show the extended desktop. It boots
Single; Control Panel → Display → Desktop is what extends it.

`xt-wire` is the **networked** XT and the only 86Box profile with a network
card: `xt-sound`'s machine plus a Novell NE1000 — the 8-bit card an XT's bus
can take — on 86Box's slirp, which NATs through the host with nothing to set
up. It boots `make ethertest`'s system disk rather than the stock one, so
`ETHER.DRV` is loaded before the first paint and The Wire's icon is on the
desktop when it comes up; DHCP binds, slirp's DNS resolves os8088.com, and
the catalog comes down over plain HTTP with no proxy in the path. B: is a
scratch 360KB disk (`build/wiredata360.img`, built once and kept) because
Add to Disk writes, and 86Box writes a floppy image back to its file.

The last sixteen put a **dedicated floppy** in B: instead of the apps disk.
`xt-weave-256` is the same 4.77MHz XT as `xt-weave` with 256KB rather than
640KB, because that is the machine the Weave runtime's memory arithmetic is
written about: it holds exactly one Weave app, and the second one refuses
before it touches the disk.
`xt-z` and `386-z` are the Frotz machines and take a **story floppy** — `xt-z`
with a 720KB 3.5" DD drive (360KB does not hold a library), `386-z` with two
1.44MB drives and a second library disk to swap in. Both carry the full 640KB,
because a Z-machine story is resident. `xt-word` and `386-word` are the Word
machines and take the **document floppy** `make worddisk` builds; `xt-word`
uses a 720KB 3.5" DD drive, `386-word` two 1.44MB drives.

These targets launch the 86Box app and are interactive. The same `vm/`
profiles CAN be scripted on Linux, headless, through upstream 86Box's
automation socket: `python3 tools/os88box.py build`, then
`python3 tools/os88box.py launch 286 --hold` (docs/86BOX.md).

## Scripted testing

`make test` boots headless with a QMP socket at `build/qmp.sock`:

```
python3 tools/mouse.py build/qmp.sock to 12 8           # the System menu
python3 tools/mouse.py build/qmp.sock down              # menus need press...
python3 tools/mouse.py build/qmp.sock to 60 30          # ...drag to About...
python3 tools/mouse.py build/qmp.sock up                # ...release to choose
python3 tools/qmp.py build/qmp.sock 'sendkey h' 'sendkey i'
python3 tools/qmp.py build/qmp.sock 'screendump /abs/path/shot.ppm'
python3 tools/qmp.py build/qmp.sock 'quit'
```

(QEMU's msmouse backend truncates large injected deltas, so `tools/mouse.py`
splits every move into ≤60px chunks and derives absolute positions by
pinning against the kernel's edge clamp first. Boot is clean, so anything you
want to click has to be launched from a menu first — and note that the bar
belongs to whichever app is in front, so a test that clicks a menu by
coordinate must click the desktop first to get Locator's menus back.)

## Secret scanning

There are no credentials anywhere in this repo or its history, and a tracked
pre-commit hook is there to keep it that way: `.githooks/pre-commit` runs
[gitleaks](https://github.com/gitleaks/gitleaks) over the staged diff and
refuses the commit if anything credential-shaped shows up.

Git does not enable tracked hooks on its own, so each clone needs a one-time:

```
brew install gitleaks
git config core.hooksPath .githooks
```

Without gitleaks on PATH the hook warns loudly and lets the commit through,
rather than making commits impossible on a machine that lacks the tool. To
bypass it deliberately -- a test fixture that is *meant* to look like a key --
use `SKIP_GITLEAKS=1 git commit` or `git commit --no-verify`. If a real secret
ever does land, rotate it; deleting the line does not un-leak it.

## License

MIT -- see [LICENSE](LICENSE). As noted at the top, the code was written with
AI coding agents; it is an experimental hobby project and, per the MIT text,
comes with no warranty of any kind.

Two things in the tree are not simply covered by that, and both are named
rather than buried:

- **The C compiler is not vendored.** SmallerC (2-clause BSD) is fetched at a
  pinned commit into the gitignored `build/cc` by `tools/setup-cc.sh` and is
  never committed here. What is committed is the hash and `tools/cc8086.py`.
- **Two of the word processors draw on the Microsoft Word for Windows 1.1a
  source code** ("Opus"), released by the Computer History Museum in 2014.
  `apps/word` takes its menu strings, ribbon and ruler layout, dialogs and key
  assignments from that release and writes real Word `.DOC` files built out of
  its documented structures; `apps/cword` takes the same menus, keys, ribbon,
  ruler and status fields, and transcribes RTF keyword and property tables from
  it — `cwrtftbl.c`, `cwrtftbl.h`, and the interpreter shape in `cwrtfio.c`. Those files carry a header naming **Microsoft Corporation** as
  copyright holder, the CHM release as the source, and the specific Opus file
  each table came from. **The CHM release carries no licence grant**; it is
  published for study, and every file in it is headed "COPYRIGHT (C) 1987
  MICROSOFT". Anyone redistributing this repository, or a floppy image built
  from it, should be aware of that and decide for themselves. The rest of both
  programs — their windows, their layout engines, their redraw paths — is
  os8088's own.

The website in the sibling `os8088-web` repository is a separate matter: it
vendors the v86 emulator (BSD-2-Clause), SeaBIOS and SeaVGABIOS binaries
(LGPLv3) and a bitmap font (CC BY-SA 4.0), each shipped with its own license.
