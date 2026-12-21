# How Music Wire was built

Music Wire (`MUSWIRE.O88`, SPEC.md §147) searches, browses and downloads
ProTracker modules from The Mod Archive through a proxy on os8088.com, in the
manner of a 2004 music store. This diary records the decisions in the order
they were made, with the pictures and the measurements behind them. The
stories and their evidence are in [the plan](plans/MUSWIRE-PLAN.md).

## The request (2026-12-18)

> Add a Music Wire app that leverages "The Wire" code and shows up on the
> desktop when a network is detected that uses a "proxy of sorts" built on
> our cloudflare backend in ../os8088-web to enable users to search, browse
> and download MOD music from https://modarchive.org/ through the proxy. Give
> this an iTunes like look and feel.

Three pieces fell out of that sentence, and each went to its own worktree:

| piece | where | who |
|---|---|---|
| the contract, the desktop link | `~/Repos/os8088-mwdesk` (`feature/music-wire-desk`) | the lead session |
| the package | `~/Repos/os8088-muswire` (`feature/music-wire`) | a package agent |
| the proxy | `~/Repos/os8088-web-muswire` (`music-wire`) | a proxy agent |

## 1. The contract first

SPEC.md §147 was written before any code, so the package agent and the proxy
agent could work against fixed bytes rather than against each other:

- **Fixed binary records, not HTML or JSON.** An 8088 reads a 16-byte `MWL1`
  header and 64-byte records with `mov` at fixed offsets; parsing The Mod
  Archive's pages is the proxy's job, on a machine that has a gigahertz to
  spare. A list is at most 40 songs (2,576 bytes), an info record 256.
- **The Wire's HTTP client, included unchanged.** `apps/thewire/wrhttp.inc`
  already does HTTP/1.0 with a worker task, a generation counter and an
  archive mode whose bytes go one at a time to a feeder with a pause. Music
  Wire includes it and supplies its names. The proof that sharing changed
  nothing for The Wire is that `build/thewire.o88` stays byte-identical.
- **One server setting.** The host and port come from The Wire's
  `WIRE.CFG`; the path prefix is always `/music/v1/`.

## 2. The mockups

`codex exec` drew the mockups from three screenshots of the running OS (The
Wire, Desk CD and WireChat on VGA) and a prompt that names os8088.com's
operating system and holds it to the OS's real constraints: the 8x8 font,
the 16-colour palette, 1bpp dithers, and the four adapters' sizes. The exact
prompt is [`muswire/design/MOCKUP-PROMPT.md`](muswire/design/MOCKUP-PROMPT.md).

```
codex exec --skip-git-repo-check --sandbox workspace-write -C <dir> \
    -i ref-thewire-vga.png -i ref-deskcd-vga.png -i ref-wirechat-vga.png \
    < MOCKUP-PROMPT.md
```

| VGA 640x480 | VGA, browsing |
|---|---|
| ![](muswire/design/muswire-vga-640x480.png) | ![](muswire/design/muswire-vga-browse-640x480.png) |

| EGA 640x350 | CGA 640x200 | Hercules 720x348 |
|---|---|---|
| ![](muswire/design/muswire-ega-640x350.png) | ![](muswire/design/muswire-cga-640x200.png) | ![](muswire/design/muswire-herc-720x348.png) |

The music-store cues the package keeps: the brushed-metal bar with three
transport buttons, the yellow LCD lozenge that names the song and shows a
fetch's progress, the search field, the source list (STORE, GENRES, LIBRARY),
the striped song list with star ratings, and the status line with the page
buttons. The 16x16 icon (`muswire-icon-16.png`) became the desktop link's
picture, read off the PNG pixel for pixel.

## 3. The proxy

The Mod Archive's XML API needs a key the project does not have (a keyless
call answers `<error>Invalid Key</error>`), so the proxy reads the archive's
public HTML pages, which answer a browser User-Agent. Findings that changed
the contract (folded into §147.2-147.4):

- **The HTML pages carry no channel count**, so a 6- or 8-channel `.MOD` can
  reach a list. `/get` reads the signature at offset 1080 and answers `415`
  for anything Tracker cannot open: that is the final filter.
- **Charts are of every format.** About 13 of 40 songs on a chart page are
  MODs, and featured has about 4. The proxy keeps the archive's page numbers,
  so a page can hold no MOD at all while there are more pages. The machine
  pages on `page < pages`, never stopping on `N = 0`.
- **`downloads.php` ignores `Range`**, so info cannot read a module's sample
  names without downloading all of it. Info's size is the page's KB figure
  until `/get` has cached the module, and then it is exact.
- **`downloads.php` answers an unknown id with 200 and an HTML page**; the
  proxy tells a 404 by the Content-Type.
- A module is read whole (1MB cap) before the status line goes out, so `413`
  and `415` can be decided, and it goes back with a `Content-Length` (a
  `FixedLengthStream` on a cache hit, as `wire.js` does).

Live under `wrangler dev` against the real archive: `list?src=search&q=space`
answered 40 songs in 2,576 bytes; `info?id=40475` answered "elysium" by
Jester, Demo Style, 4 channels, 112,709 downloads; `get?id=40475` answered
130,010 bytes identical to a direct download.

**Who the proxy says it is.** The first proxy sent a Chrome User-Agent with
"os8088.com Music Wire proxy" on the end, because the archive had once
answered a bare client with 403. Asked plainly as `os8088.com Music Wire
proxy (+https://os8088.com/)`, the archive answered 200, so that is the
string now. The archive's `robots.txt` disallows, for every agent, the
search pages, `downloads.php` and the XML API's `xml-tools.php`. The proxy
is not a crawler: every fetch is one a person asked for, and every answer is
cached. Still, the archive's door for programs is the API with a key, so
nothing is deployed. The first deploy waits for a key and the archive's
say-so, and `MUSIC_RESTING=1` turns the proxy off if the archive asks.

## 4. The desktop link

"Shows up on the desktop when a network is detected" met a design rule:
§26.7 gives the network driver ONE service item, The Wire's zone, and a
second is refused by design. A second kernel zone would have shifted every
zone index and cost resident bytes on every machine, most of which have no
network card.

**The icon is a link, which a driver adds.** A link (§26.8) is a shortcut in
all but who made it: it draws, opens, moves and is removed by every route a
shortcut has, and it lives in CTRL.DRV, which is loaded only when a shortcut
changes. `drivers/wirezone.inc` (in ETHER.DRV) adds one after it
registers the Wire, and removes it before it withdraws. CTRL.DRV gives a new
mark, `'N'`, its own rules: the row lives on the boot volume, is never saved
to SYSTEM.CFG, is refused quietly when `SYSTEM\MUSWIRE.O88` is not there,
and can be removed without a system disk.

**The first route cost a rung.** It taught `OSAPI_DESK_ITEM` that a driver's
`AL = 3` and `AL = 2` meant a link: six bytes of `.cold`. kern_big absorbed
them, but on kern_emu the six bytes crossed a paragraph boundary and the
kernel crossed a 512-byte rung, costing every emu machine 512 bytes of RAM:

```
kernsize[emu]: *** the kernel rung CROSSED: 186 -> 187 steps of 512 ***
```

**The route that shipped costs nothing.** The door decides who is calling by
an identity test, the caller's DS against the published drivers' segments.
So the driver calls with DS **one paragraph up** from its own segment and SI
16 bytes lower. These are the same bytes, but the segment is no driver's, so
the call reaches the package half. On kern_mega a segment is a selector, so
the alias comes from `OSAPI_SEG` `SEG_SUB`, which answers the same selector
each time it is asked. After the change every section of all three kernels
measures +0:

```
kernsize[emu]:  rungs  kernel 95,232 +0 (17 left, was 17)
kernsize[mega]: rungs  image 50,688 (289 left)  cold 50,176 (85 left)  low 6,144 (32 left)
```

CTRL.DRV's settings core grows from 3,424 to 3,609 bytes (7 to 8 sectors).

**A bug found on the glass.** The first boot showed no icon. A QMP read of
the shortcut table found eight rows, all of them `0xFF` garbage.
`sc_m_nhere`, which checks that the file exists, walked the path with
`dskw_stat`, and `dskw_stat` spends DX, which held the caller's record
segment. The add then copied a record from the wrong segment and refused it.
Saving DX across the walk fixed it.

Checked under QEMU with an NE2000 (`ne2k_isa` at 0x300, IRQ 3):

| | |
|---|---|
| ![](muswire/desk/link-vga.png) | A 1.44MB system disk with `SYSTEM\MUSWIRE.O88` and ETHER.DRV: `Music Wire` beside `Wire`. The `Normal` link below is an ordinary shortcut from a hand-built SYSTEM.CFG that also carried an `'N'` row, which the boot reader dropped (one Music Wire icon, not two). |
| ![](muswire/desk/nolink-360.png) | The 360KB networked system disk, which has no room for `MUSWIRE.O88`: no icon, and no shortcut row was even claimed (`sc_nrows` 0). |
| ![](muswire/desk/unloaded-vga.png) | Unloading ETHER.DRV in the Control Panel takes both the Wire and Music Wire away; Load puts both back (zones 2 and 3, read over QMP). |
| ![](muswire/desk/opened-placeholder-vga.png) | Double-clicking the link launches `SYSTEM\MUSWIRE.O88`. This disk carried a placeholder package (Hello), from before the real package existed. |

## 5. Shipping

`MUSWIRE.O88` joins `$(SYSOPTIONAL)`, the list CDRack already uses for "the
roomy system disks and the live media". That puts it in `SYSTEM\` on the
720KB, 1.2MB and 1.44MB system disks, on kern_mega's, and on the live USB
and CD. `network360.img` carries a copy at its root. The 360KB system disk
does not have room for it (17 clusters free), and so it gets no icon. The
Wire catalog record waits for the release.

**One cluster was lost on the way and taken back.** The first full build
left `setup-360.img` at 706 of 706 clusters, and the file listing showed why:
NET.DRV, the parallel cable's driver, also includes `wirezone.inc`, and the
link record took it from 3,572 to 3,697 bytes, 7 to 8 clusters. ETHER.DRV
(11,602 to 11,726) and CTRL.DRV (18,045 to 18,227) stayed inside their
clusters. The cable's machines are the XTs that boot the 360KB system disk,
which shows no icon anyway, so the link is ETHER.DRV's alone (`WZ_MUSIC`),
and NET.DRV is byte-identical to main again.

## 6. kern_mega

kern_mega runs the same `MUSWIRE.O88` (it is not one of `$(MEGAPKGS)`): the
package reaches memory only through the segments its claims answer, never
by adding paragraphs, so a selector is as good as a segment to it. The
package's own row ran on kern_mega on 86Box (`OS88_MEGA=1
OS88_MEGA_EMU=86box`, an NE2000 on 86Box's slirp) and passed every assertion
in 207 s: list, info, a 116,085-byte download byte-identical on B:, Play
opening Tracker, the library, and the no-network face. The 86Box was a
native arm64 build of the tree's pinned, patched source (`tools/86box/
build.sh` with `CMAKE_PREFIX_PATH=/opt/homebrew/opt/qt@5`, Homebrew's Qt 5
being keg-only); on macOS it lands as an `.app`, so `OS88_86BOX` names the
binary inside the bundle and its `.patches` record was written beside it.

## 7. The faces, against the mockups

The first working package drew the list as text runs with `*....` ratings and
text transport buttons, far from the mockup. The polish pass put each row,
source row and the header into one composed 1bpp band with one BLIT1, drew
the stars, gave the source list its icons and the transport its round disks,
and opened the window at the mockup's size. The first composer went through
`os88gfx.inc` and cost 841 ms a full repaint on the VGA XT against the old
face's 629; a byte-grid composer (glyph rows ANDed straight into the band,
stars as six pre-inverted strips) brought it to 630 ms with 16-pixel rows,
stars and icons: the same cost for the mockup's look. A selection change went
from 98.9 to 116.4 ms, most of it the list's scroll bar thumb, which 16
visible rows now need where 28 did not. The side-by-sides are
`docs/muswire/shots/compare-{vga,ega,cga,herc}.png`.

## 8. Play from memory

**The ask (the owner, 2026-12-18):** Music Wire should load a song into
memory and play it from there by default, and write a disk only when the
user chooses Download.... Three ways were on the table: a new OS call that
hands a memory block to Tracker, Tracker streaming the song through HTTPFS,
and a RAM disk. **The owner chose the RAM disk**: RAMDISK.DRV already makes a
volume out of memory, Tracker already opens files, and The Wire's
`wr_ramck` (§92.14) already walks the IDENT, STATE and MOUNTC verbs to put
a store up for a download. Nothing in the kernel or in Tracker changes.

**What was built, and withdrawn.** Play brought RAMDISK.DRV up when it was
off, mounted a store sized to the song, fetched the song into it with
Download's writer and opened it in Tracker; closing Music Wire unmounted the
store through a new `RDPV_UNMOUNT` verb. It worked on kern_big, on kern_mega
on 86Box and on every face, but it needed both a RAM disk driver and Tracker
on the machine, and the song sat in memory twice on a machine without
extended memory (Tracker reads the whole module into a claim of its own).
Section 9 replaced it the next day with a player inside Music Wire, before
the round was merged: `RAMDISK.DRV` went back to main's bytes and the
route's shots left `docs/muswire/shots/`. One lesson outlived it: the LCD's
32 cells cannot hold a refusal and its remedy on one line, so the reason
goes on line 1 and `Download... saves it` on line 2.

**Downloads cut short on the XT.** The owner's first run on an 86Box XT got
lists and songs, but downloads stopped part way with `Music Wire stopped
answering`. The live proxy was fine at 2 KB/s with curl, so the next test was
what the edge does at the END. With `Connection: close` it sends the whole
348 KB body in half a second, then its FIN, and about 8.5 s later a reset if
the client has not closed. Through libslirp (QEMU and 86Box both use it) the
host socket has the whole body long before an XT has read it, and slirp
answers the reset by dropping the guest's connection with every byte it had
not yet passed on. Half-closing after the request was tried and fails: the
edge takes it as a client that gave up and sends nothing. `Connection:
keep-alive` works: at 5 KB/s the socket stayed established for 72 s and the
body arrived whole. Music Wire already finishes at `Content-Length`, so the
request's one header is the whole fix (+2 bytes). The row's host now plays
the edge: a FIN and a reset 0.5 s later for a request that asks to close.
Before the fix that host broke the 116 KB download, as on the XT. The
Wire's own request still asks to close and its archives are bigger. An 860
KB one was reset 9.5 s in with 560 KB unread.

## 9. A Wire app with its own player (2026-12-19)

**The ask.** The owner, looking at a system disk: "It looks like the disk
image does not have TRACKER built in. Could we make "Music Wire" a
downloadable app from "The Wire" instead of baking it into the operating
system and then upgrade "Music Wire" so that it includes music playback
built in?" Section 8's RAM disk route depended on both a RAM disk driver
and Tracker being on the machine, and on the small disks neither is. The
decisions taken with the owner (SPEC §147.9-147.11,
`docs/plans/MUSWIRE-PLAYER-PLAN.md`):

1. Music Wire leaves every OS disk and becomes a Wire record.
2. The desktop network link goes. Without `SYSTEM\MUSWIRE.O88` on the boot
   volume it names nothing, and The Wire's own shortcut question (§92.17)
   already makes an icon for a program installed on a hard disk.
3. Play plays inside Music Wire, with Tracker's replayer.
4. Section 8's RAM disk route comes out and `RAMDISK.DRV` goes back to
   main's bytes. The `Connection: keep-alive` fix stays.

**Tracker's code, included rather than copied.** The replayer
(`trkplay.inc`) was already an include. The ring stream was not: its
constants, the ring's choice and grant, a half mixed and staged, the close
with its drain, and the worker's feed pass all lived in `tracker.asm`. They
were moved, verbatim and in place, into three includes (`trkring.inc`,
`trkstream.inc`, `trkfeed.inc`). The test was seven builds of Tracker:
shipped, `PKG_MEGA`, both `TRK_VSH` tables, `TRKLOG`, `TRKDBG` and the
logging build with every `TTX` switch. Each assembles to the same bytes
before and after the move. `trk_reloc`'s body became the `MP_REBASE` macro
for the same reason. `TRK_STREAM_ONLY` leaves out the three routines that
belong to Tracker's face.

**No speaker.** Tracker's PC-speaker path is the one part that could not
come along. It plays inside an `FSXF_RATE` bracket that freezes the desktop
and paints Tracker's own window, so it cannot run beside a network fetch in
a desktop window. Music Wire plays through a Sound Blaster's background PCM
stream, and without one Play says so and points at Download.... Tracker
plays a saved song on the speaker.

**One claim, filled by the worker.** The client's archive kind already
feeds every body byte to `wr_afeed` one at a time, and The Wire's own
pause lets the UI task act between two bytes. Music Wire's Play pauses at
the FIRST byte (`WW_SIZE`): by then `Content-Length` is known, so the UI
task makes the one claim the module needs - a paragraph claim on a
real-mode kernel, an `OSAPI_MEM_HUGE` run of selectors on kern_mega - asks
the sound driver whether a ring would still fit beside it, stores the
banked byte and lets the worker go on. From there the worker writes each
byte straight into the claim and steps its own window every 64KB. No piece
buffer, no file, and the client file itself is unchanged. A claim that
cannot be made closes the socket and says `Too big for memory` over
`Download... saves it`; the gate's 900,000-byte module is refused that way
on kern_big's 640KB.

**The worker feeds the ring first.** Music Wire's worker is The Wire's loop
with Tracker's in front of it: each pass feeds the stream (`trk_feed`),
updates the clock, and only then gives the HTTP client a step, and only if
the ring's lead is at least two halves. The UI task draws the LCD as
before, and the worker repaints just the clock line and the bar once a
second.

**The XT.** On 86Box's XT (8088 at 4.77 MHz, VGA, a Sound Blaster 2.0, an
NE1000 on slirp, 5,500 Hz), with Beverly Hills Cop (116,085 bytes) loaded
in 24 s and playing. Heard time is the stream's consumed samples over the
rate; a ratio under 1 means the stream underran.

| During playback | Guest time | Heard / guest | Ring lead, lowest sample |
|---|---|---|---|
| nothing | 10.1 s | 1.00 | 6,144 of 8,192 |
| Down: one song's record (256 bytes) | 20.3 s | 0.99 | 6,144 |
| Next >: a 2,576-byte list and a record | 40.0 s | 1.00 | 2,048 |
| the Save chooser walked to B: | 6.8 s | 0.49 | - |
| Download... of 60,000 bytes to B: | 36.9 s | 0.61 | 0 |

The network is not the problem; the floppy is. The chooser's directory
reads and the download's 16KB writes hold the machine long enough for the
ring to run dry. So on a tier-0 CPU Download... now pauses a playing song
before the chooser opens, and `>` resumes it where it was; measured again,
the download took 29.6 s instead of 36.9 s and the song stayed paused
throughout. 86Box is not cycle-accurate, so these are a "does it keep up"
measure, not an XT timing; MartyPC, which is, has no network card.

**What it costs.**

| Item | Before | After |
|---|---|---|
| `MUSWIRE.O88` image | 17,627 (#506's RAM-disk round; main's #505 build 13,568 packed) | 24,362 |
| `MUSWIRE.O88` packed (LZ4) | 14,128 | 19,539 |
| `MUSWIRE.O88` bss | 7,482 | 16,532 (the replayer's tables) |
| its region at run time | - | 40 KB, plus a 3 KB list claim and the module's own bytes |
| `ETHER.DRV` | 11,726 | 11,602, identical to the build before #505 |
| `CTRL.DRV` | 18,227 (`MODS_SIZE` 3,611) | 18,045 (`MODS_SIZE` 3,424), the build before #505 but for its build number |
| `RAMDISK.DRV` | 4,605 | 4,595, main's |
| `TRACKER.O88` | 32,077 | identical in all seven builds |
| kern_big | 95,232 | 95,232 (no section moved) |

The packed package no longer fits the 16KB the 360KB network disk used to
budget for it, which is one more reason it lives on The Wire.

**The row.** `tests/muswire.py`'s steps 7 to 15 now drive the player on
QEMU's SB16: the claim holds the module byte for byte, the clock runs,
`>` pauses and resumes, Play on the held song starts it again without a
fetch, the library's copy plays with no request, a hostile list is fetched
while a song plays and the song keeps playing, `>>|` and `|<<` play the
neighbouring rows with one module claim held, `>` stops a slow load,
closing leaves none of Music Wire's claims in the kernel's table, a module
too big for memory is refused at its length, and with no Sound Blaster Play
says so and fetches nothing. Removing `mw_onclose`'s own free did NOT turn
it red: the kernel takes a closing package's claims, and SOUND.DRV its
stream and grant, by itself. The close path stays as the contract says, and
the row's deliberate failure is the other free: without `mw_pdrop` before a
new Play, `>>|` leaves two module claims and step 11 fails.

## 10. Two follow-ups (2026-12-19)

**The Wire keeps the connection alive too.** Music Wire's keep-alive fix
(section 8's last part) went into The Wire's own request, since the two share
one HTTP client and The Wire's big archives had the same exposure
(`XMASTREE.WPK` reset 9.5 s in with 560 KB unread). Every Wire path on
os8088.com answers an HTTP/1.0 keep-alive request with a `Content-Length` and
no chunking. `tests/thewire.py`'s host now plays the edge the way
`tests/muswire.py`'s does; with `Connection: close` put back, the row loses
archive tails (`HUGE.BIN` 952,320 of 1,050,000 bytes) and fails the header
check. SPEC 92.4 now carries the reason and 147.2 points at it.

**The kern_mega B: read-back was the row, not the launcher.** The earlier
note blamed the 86Box launcher for booting a different B:. Logging the
launcher's close showed the right files mounted and copied back, but
`BEVERLY1.MOD` was in **A:**`\MEDIA`. The Save chooser's pool block is the
previous chooser's, reused, and its `FS_DRV` and `FS_MOK` keep that one's
values until the new listing is in. Step 5b had walked its chooser to B:, so
step 6 read "B:" at once, skipped the walk, and pressed Save on the A: the
new chooser was opening on. QEMU lists before the 1 s cap runs out; kern_mega's
86Box keeps real floppy time and does not. The row now waits for the UI to go
idle after the chooser opens and after each Drive click, and kern_mega passes
whole: 346 s, `BEVERLY1.MOD` byte-identical on B:.

## 11. MIDI files (2026-12-21)

The owner asked whether Music Wire could stream MIDI files from a website, and
whether we could keep them in our own store. The first site named,
midi-archive.com, states no licence, and most of its songs are commercial, so
it was turned down. The Mutopia Project publishes a licence with every piece.

**The store.** `tools/mutopia.py` in os8088-web read 2,124 piece pages and
2,122 MIDI files or zips, three connections at a time. 5,063 files came out,
37.4 MB. 120 were left out: 50 over the sequencer's 63 KB, 58 the same bytes
as another, five with nobody to credit, seven missing. One opera is a zip of
105 files, which broke a two-digit part number. A few pages give an address
where a name should be, and the index keeps only the part before the `@`.
Cloudflare refused the import at 1,200 requests in five minutes, so it now
paces itself.

**The engine.** MIDIRack's sequencer, voices, FM and MIDI-out files needed no
change. Four pieces were in files Music Wire could not include whole, so they
moved to files of their own and MIDIRack includes them where they stood. Its
image is the same 37,496 bytes. Music Wire is 36,279 bytes, from 28,272.

**The memory.** The engine wants 1.2 KB of state and 3.8 KB of tables. One
song plays at a time, so both lie over Tracker's render buffer and volume
table, and the bss grew by six bytes.

**What the first run found.** Everything played. The search field, though,
read `ragtimeebris` after `space debris` was erased and `ragtime` typed.
Backspace had never moved the text's terminator, and it had been that way
since the first release. The gate's "no sound card" machine also turned out to
have an FM chip, which nothing had asked about before.

**On a 5150** (MartyPC, AdLib): a 22 KB rag is ready 3.6 s after it has loaded
and a 30 KB toccata 6.0 s, both spent measuring the song's length with the
desktop waiting. Neither was ever behind while playing.

**On kern_mega** (86Box, a 286 with a Sound Blaster 2.0) the whole gate passes
in 364 s, the FM chip and the bare speaker both. The song is an `OSAPI_MEM_HUGE`
selector there and the sequencer reads it through the same word.

| Hercules | CGA |
|---|---|
| ![Music Wire playing a MIDI file on Hercules](muswire/shots/herc-midi.png) | ![Music Wire playing a MIDI file on CGA](muswire/shots/cga-midi.png) |
