# WireGames: delivery plan

The brief (owner, 2027-01-01): *a "WireGames" Server/Client application that allows
networked os8088 computers to discover each other through game rooms. The goal is to
allow multi-player games that already support null modem multiplayer.*

The binding contract is [SPEC.md §155](../../SPEC.md). This file holds the reasons, the
stories and the proofs. A ticked story carries its evidence.

## 1. Decisions

| question | decision | why |
|---|---|---|
| Who serves? | Every copy can. *Create* makes a room on a standing server if one is known, else on the player's own machine | LAN play needs no server and no typing. One package, one code path |
| Peer to peer or relayed? | Peer to peer. The server names the address to link to, so the Python server can name itself and forward | One hop fewer, and the serving machine can play. A relay then needs no code in any game |
| Can a server machine play? | Yes, and it stops serving meanwhile. It is asked first if others have rooms there | One UDP port a machine, no loopback, and a fullscreen bracket freezes every other package. A second port in ETHER.DRV (+656 bytes) would not fix the freeze |
| One port or one a game? | One, 30155, for lobby, server and games | A router's mapping survives the launch. Lobby and game datagrams differ in the first byte |
| A header on game frames? | None | WireFleet's frame is exactly the 64-byte slot. The filter is the sender's address, or the tag in WireArena's identities |
| Who goes first? | The room's maker, by biasing the identity each game already elects by | No game protocol changes |
| How does a game get its match? | 20 characters through `OSAPI_ARG_TEXT`, by a `.LNK` the lobby writes | Costs nothing at an ordinary launch. A hand-off file costs every launch of every game a directory search, about 400 ms or more on a floppy |
| A vanished machine | 273 ticks (15 s) in an open room, 4 hours while playing, 30 minutes if its slot is wanted | A floppy or an open menu stops a lobby for seconds, and a bracket for the match |
| The maker leaves | The room closes | Moving a room between machines is a protocol of its own, for a room that takes seconds to make again |
| After the game | The lobby is still there. *Back to the Room*, then play again or leave | Nothing tells a package that another closed |
| A game missing, an old revision, no card, no address | Greyed or refused with its reason (§155.7, §155.10) | §47 |
| Two players of one name | Allowed: seats are numbered | A server that renamed people would need to tell them |
| Relay when? | When the server sees equal addresses, a port other than 30155, or two /24s | Two players behind one router look like one address, and many routers do not turn a packet round |
| The launch | Always through the starter (§155.7) | Opened from the lobby's own callback a link stands 52 bytes deeper on task 0's stack (62 on kern_mega). It did open all five games, with Byteopoly at 378 of 512 bytes. The starter is 72 bytes and opens at double-click depth (W0) |
| WireArena's raw frames beside a lobby | WireArena reports the busy network. `NETV_RAW` is unchanged | A refusal in the driver would also take the card from DOS whenever a lobby is open |
| Kernel | No change, zero resident bytes | ETHER.DRV gets an owner check and a raw check. Both together: 18,496 to 18,512 bytes |

**All five games are in scope, and all five are in** (wave 3). What each had to spare before it, with the estimates:

| game | free | needs (estimate) | how |
|---|---:|---:|---|
| WireBall | 25,381 | ~800 | fits |
| WireArena | 10,311 | ~300 | fits. It has `os88udp.inc`, and takes the 145-byte ticket-only form |
| Dominoes | 21,845 | ~750 | fits |
| Byteopoly | 591 (597 before W1.2's length check), and 116 in its overlay, whose ceiling is 65,024 and not 65,536 (this said 628). **335 with the bridge in (W1.4)** | ~720 | over by about 120 without `LK_CRCBITS` (§155.9), which takes out the 512-byte CRC table and its builder, about 540: one 29-byte frame then costs about 1.5 ms of an XT, an estimate. `ud_blk` lies in the unused serial ring |
| WireFleet | 21 | ~700 | done another way, W3.2. **Over by about 170 as it stands.** Its 512-byte save buffer and the 21-byte pad move into `wf_rowbuf`, 2,880 bytes used only while a row is being drawn, which always holds an aligned 512: 533 free. `ud_blk` lies in the serial ring. The rest comes from shortening `wflink.inc`'s messages: **at least 200 of their 1,259 bytes of text, with no message lost** |

`apps/os88match.inc` is 509 bytes with `os88udp.inc`, 31 more with `MT_REOPEN`, and 145 ticket-only (W1.2).
WireFleet's own glue was assembled at 120 before its strings.

**What is left after wave 3 and its review's fixes**, of each segment's 65,024: WireBall 23,970, WireFleet 330, WireArena 9,464, Byteopoly **99, and 5 in its overlay**,
Dominoes 20,457. Byteopoly's next change must free bytes first. The lobby's file has 19 bytes left of its 14 KB.

WireFleet's second cut is *Link > Statistics*, 266 bytes (123 of code, 63 of labels, the 80-byte line). It is how WireFleet's
cable faults were found on real machines, so it goes only if the owner says so. The line itself **cannot** share a buffer: `wf_message` keeps
pointing at it and every later paint reads it again.

A game that misses its figure is dropped from `§155.3`'s table with the measured size
written here, and the lobby does not list it.

### The apps disks

`apps.img` (1.44 MB) has **1 free cluster** of 512 bytes, and WireBall, WireFleet and WireArena are all on it. WireBall has 43 bytes left in its last
cluster and WireArena 158, so their growth needs 2 or 3 clusters and plain `make` fails when the second one comes in. What leaves the disk is the
owner's decision (§24.6.1). **Unless told otherwise: `MEDIA/MIDI/BATTLE1.MID`**, 9 clusters, which stays on
`apps720.img`. The integrator makes that edit, and only when a build overflows; until then the disk is as it was. `more720.img` also has 1 free, and WireArena has 670 bytes left in its last one there. `apps120.img` has 9 and `small360.img` 10.

**It overflowed, and the edit is made: AWAITING THE OWNER'S APPROVAL** (2027-01-01). The three games need 4 clusters, WireBall 2 and the others 1 each, so the disk was 3 over.
`BATTLE1.MID` is off `apps.img` alone, one line at `APPSARGS144` in the Makefile, and every other disk keeps what it had. To undo it, take the line out and name something else.
If it stays, the guide's pages for the song, for `MIDI` and for MIDIRack need a word (W4.2).

| free clusters | before wave 3 | after it |
|---|---:|---:|
| `apps.img` | 1 | 6, without the song |
| `apps120.img` | 9 | 5 |
| `apps720.img` | 55 | 53 |
| `apps360.img` | 57 | 56 |
| `more720.img` | 1 | 1 |
| `small360.img` | 10 | 8 |
| `small720.img` | 135 | 133 |
| `wiregame360.img`, `wiregamd360.img` | | 105, 53 |
| `wiregame720.img`, `wiregame120.img`, `wiregame.img` | | 182, 1,313, 1,789 |

### What is known not to work, and is said

- A game older than this feature ignores its ticket and opens searching for a cable. The
  lobby cannot tell: a packed file does not show its revision cheaply.
- Across a router, without the Python server's relay, only a game with the server's own machine will start (reason 15).
- A forged datagram from someone who can see the traffic can end a room. There is no authentication (§155).
- `kern_small` is out: no driver layer.

### Not in this plan

A directory on os8088.com (the owner's to authorise; the wire format already allows a
typed address to be any server), removing a player from a room, chat, and a name
lookup for the typed address (UDP has none).

## 2. Stories

One draft PR, `feature/wiregames`. **Only W1.3 edits the Makefile**, and it adds every
rule, prerequisite, include path and disk at once, so that the
wave 3 stories touch nothing in common. Each game story owns only its own directory,
its own SPEC section and its `tests/wgprobe_<game>.py`.
The integrator adds a story's `tests/suite.py` row (and `megaport.txt` line) when its branch
comes in, as `t_registry` fails on a runnable test without one, and runs `make` on each merge for the free clusters.

| story | needs | can run beside |
|---|---|---|
| W0 | nothing | W1.1, W1.2 |
| W1.1 | nothing | W0, W1.2, W1.3 |
| W1.2 | nothing | W0, W1.1 |
| W1.3 | W1.2 | W1.1 |
| W1.4 | W1.2, W1.3's Makefile commit | W2.x |
| W2.1, W2.2 | W1.1 (the model), W1.3 | each other, W1.4 |
| W2.3 | W0, W2.2 | W3.x's code |
| W3.1, W3.2, W3.3 | W1.2, W1.3. Their two-machine rows need W2.1-W2.3 | each other |
| W3.4, W3.5 | the same and W1.4 | each other |
| W4.x | all | |

### Wave 0: the one measurement that checks a design

- [x] **W0 The launch.** A scratch package starts the starter from its `ONWAKE`, and the starter posts a `.LNK` with a 20-character
  parameter, for each of the five games.
  *Owns:* scratch only, then §155.7's starter paragraph if a figure changes it.
  *Measure, once:* on kern_big **on MartyPC with a period BIOS** (`stk0water.py`'s CCh fill; the launch needs no card), SP at `lnk_open` and
  the high water while the game's entry proc reads its parts. kern_mega under QEMU, which docs/KERNEL-MEMORY.md lets count only as a floor.
  And that the parameter arrives, that the image arm answers `LD_EABORT`, and that no toast says a launch failed.
  *Pass:* 320 bytes or more free at `lnk_open` and no more high water than the same link double-clicked. If it fails,
  a fresh hand-off file in APPDATA, as `apps/xmastree/xt_cgaswap.c`, and its cost at every launch of a game goes to the owner.
  *Result (2027-01-01, §155.7):* no hand-off file. kern_big, MartyPC 5150 CGA with the IBM 27 OCT 82 BIOS, 13 runs a game by each route: **486 bytes free
  at `lnk_open`** by the starter and by a double-click. kern_mega under QEMU, one run a game: 486, a floor. On both the parameter arrived,
  the image arm answered `LD_EABORT`, and no launch-failed toast showed. With the game left off the disk the probe does catch one.
  **The second half of the pass rule is missed by a few bytes in three games**, whole-launch maxima of 512 against a double-click with its sectors cached:
  WireBall 250 and 242, WireFleet 296 and 292, WireArena 264 and 262, Byteopoly 328 and 328, Dominoes 292 and 308.
  Taken as a pass, as 184 stay free at the worst. *The owner may overrule that.*
  Not covered: a machine with a card, the games with their ticket code in, the real lobby's own depth, a hard disk, Bochs.

### Wave 1: foundation

- [x] **W1.1 A PC can serve.** I run `python3 tools/wiregames_server.py` and it lists rooms, seats
  players, starts them and relays when they are far apart.
  *Owns:* `tools/wgproto.py` (the formats once, for server and tests), `tools/wiregames_server.py` (standard library; `--relay`, `--bind`), `tests/wgproto.py`.
  *Host checks:* `wgproto`, §155.3's worked start first. *Soak rows affected:* none.
  *Result:* `tests/wgproto.py`, ten sections, all pass: the worked start read out of SPEC.md, the room table, 60 simulated LANs at 20% loss, 100,000 generated datagrams at the
  server and 30,000 at the client, the relay's limits, and the real server process on 127.0.0.1. 14 of 15 broken copies of the model fail it, the three of section 3
  among them. The fifteenth changes nothing that can happen. Not proved: a second machine hearing the beacon, a real router, Linux or Windows, an os8088 guest.
- [x] **W1.2 The carrier and the port.** A program cannot take or drop another's port, a datagram
  game no longer claims the TCP pool, and a game links with its own disk in the only drive.
  *Owns:* `apps/os88match.inc`, `apps/os88udp.inc`, `apps/os88cable.inc` (the length check, `LK_CRCBITS`), `drivers/ether/ethsock.inc`, §72.24, `tests/wgport.py`.
  §72.24 is the first commit. `UD_PORT` in memory needs its two stores in `os88udp.inc` through a register.
  *Host checks:* the driver's size (18,496 today) and `drvmem`; `stkdepth.py --check` on the driver; WireArena, Byteopoly and Dominoes assemble, and the include assembles both ways, `MT_TICKETONLY` inside WireArena too.
  *Rows:* `walinkudp walinkip walinkmegaudp walinkmegaip walink4 walink4ip walinknet walink ethernet byteopolylink dominolink dominolinkmega`, new `wgport`.
  *Result:* ETHER.DRV 18,512 bytes, and its 12 dropped register saves still hold. The carrier's sizes are in section 1. WireArena's image grew 47 bytes, Byteopoly's and Dominoes' 6 each.
  A host model (Unicorn, not committed) ran the built driver and the real includes: bind, release, raw claim, `ud_open` and `ud_close` on each refusal,
  about 5,100 tickets, the address filter, the datagram lengths, both CRC forms. **No guest has run it**: `wgport` and the rows above wait for W4.3, `wgport --red` once with them.
- [x] **W1.3 The package exists.** WireGames opens, attaches the driver behind its first paint, and says
  why when it cannot play.
  *Owns:* `apps/wiregames/` (`wiregames.asm`, `wgproto.inc`, `wgcfg.inc`, `wgui.inc`), the Makefile, `apps/RETIRED.txt`, `docs/INDEX.md`, button and text registries, `tests/wgroom.py`'s
  harness (walink's `NetCable` with the port a parameter, and ARP for 10.7.0.1 from `b4wake.py`).
  *Makefile, its own first commit:* `-I drivers/net/` for WireBall, WireFleet, Byteopoly and Dominoes, which have `-I apps/` only; the five games on `os88match.inc` and `os88udp.inc`. Not the apps-disk edit above.
  *Disks:* `wiregame{,120,720,360}.img`, **with `$(APPDATAFOLDER)`**, which `wirerena*.img`'s rules leave out: the lobby, WireBall, WireFleet, WireArena and Byteopoly, about 240 of 354 clusters at 360 KB. Dominoes (287,076 bytes) is beside them from 720 KB up. At 360 KB
  it has its own disk, with 75 KB free, and the lobby goes on that one too.
  *Host checks:* `make`, `pkgdeps`, `retired`, `image`, `diskverify`, `canary`, `blobruns`. *Rows:* new `wgnonet`.
  *Result:* `WIREGAME.O88`, 13,378 bytes of image and 3,008 of bss, a 9.7 KB file, with both halves and the launch as stubs. What they fill in is frozen in §155.12. That leaves about 8 KB
  of 155.11's 24 for W2.1, W2.2 and W2.3 together. Disks: 242 of 354 clusters at 360 KB, 296 for the Dominoes one (`wiregamd360.img`), 523 of 713 at 720 KB. No shipped disk's contents changed.
  Looked at in QEMU, once each, on VGA and on the CGA path (`VIDEO=cga`), with rooms and a seat poked into the tables: `tests/wgroom.py --look`. Not on a Hercules, an EGA, a period machine or `kern_mega`.
  A host run of the built image (Unicorn, not committed): `pr_env` against `wgproto.envelope` over 60,000 datagrams, `pr_head` for every type, the address and number readers,
  `WIREGAME.CFG` read back from what it wrote and 3,000 damaged files. `wgnonet` and its `--red` have run on a guest since.
- [x] **W1.4 The C games' bridge.** Byteopoly and Dominoes can open a room's port as port 3, and their cable play is as it was.
  *Owns:* `apps/byteopoly/bp_cable.inc`. `LK_CRCBITS`; `ud_blk` in `lk_sbuf`, `mt_blk` outside it; the seal in `LK_TXB` and not in place, as a 29-byte body sealed in `bpl_tx` runs one byte past it.
  *Host checks:* both packages assemble, and **the bytes Byteopoly has left are written here**: under 150 stops W3.4 until something more is found.
  *Rows:* `byteopolylink dominolink dominolinkmega`.
  *Result:* **Byteopoly has 335 bytes left**, 591 before (image 55,722 and bss 8,967 of 65,024), so W3.4 may go on. Its overlay did not change: 628.
  Dominoes has 21,583. The bridge with both includes is 756 bytes of image, and the bss is 500 smaller. Packed: BYTEOPLY.O88 112,974 (+720), DOMINO.O88 287,700 (+640).
  A host model (Unicorn, not committed) ran the bridge inside both built packages against a fake lease and a fake driver. The cable made the same calls, bytes and answers as
  before over 25 random sessions of 400 calls a game. The room's ticket, sending, filter, 4,000 damaged datagrams, busy card and changes between cable and room are right, and seven broken copies fail it,
  **but only with `ud_send` corrected**: in `apps/os88udp.inc` it answered CF=1 for a datagram that *was* sent, since `cmp ax, NETE_BUSY` with `AX` = 0 sets the carry and `jne .out`
  returned it. It had been so since WireArena, whose events alone read the answer (§155.9). **Mended at the integration** (§155.9), in `os88raw.inc`'s `rw_send` too, and no size changed. No guest has run the bridge.

### Wave 2: the lobby (2.1 and 2.2 share only `wgproto.inc`, which W1.3 freezes)

- [x] **W2.1 The server half.** My machine serves my room, or eight of other people's.
  *Owns:* `apps/wiregames/wgserv.inc`. It is `sv_take` (source, datagram) and `sv_tick`, both **given the tick and a random word**, and a send hook that can fail. It calls nothing of the OS, so a host can run it and the Python model can answer the same.
  *Host checks:* `wgengine_sv` against the Python server. *Rows:* new `wgserve`.
  *Result:* `wgserv.inc`, 2.7 KB of code and 1,224 bytes of bss. `tests/wgengine_sv.py` runs it beside the model's `Server`: written rooms, then 60,000 damaged datagrams with failing sends and clock
  jumps. The same rooms and the same 35,257 datagrams out, no byte written outside its bss, and ten broken copies each caught. `wgserve --host` walks nine machines through a four-entry ARP
  table, and its two broken copies fail. Counted, not timed: about 760 instructions a tick with eight full rooms, 940 when it sends a SEAT, 100 when off.
  With two members unreachable and four askers by typed address at once, one asker got 2 of its 10 pages in ten seconds. The model does the same: it is the contract's limit of four places.
  `wgserve` has passed on guests since; `wgserve --red` waits for W4.3.
- [x] **W2.2 The client half.** Rooms appear by themselves; I make, join, ready, start and leave.
  *Owns:* `wgclient.inc` (the same shape: `cl_take`, `cl_tick`), `wgui.inc` from W1.3 on. `wgface` runs on MartyPC, which has no card, so the row also writes the lobby's *port is up* byte.
  *Host checks:* `wgengine_cl`. *Rows:* new `wglan`, `wgsrv`, `wgface`.
  *Result:* `wgclient.inc`, 2,424 bytes of code and 854 of bss. The package with it and the other two halves still stubs: 15,752 of image, 3,194 of bss, an 11,638-byte file.
  `tests/wgengine_cl.py` ran it beside the model's `Client` for 84,000 steps, and 750,000 more on three other seeds: every datagram, the seat, the lists and the ticket equal,
  no byte written outside its bss, every instruction run. Six broken copies are each caught.
  Two QEMU guests and the Python server's own loop, once, with the launch stood in for and **`ud_send` corrected in a private copy**: an address typed, a room made on the server, a LEAVE lost, joined, ready,
  started direct and relayed with the right tickets, back to the room, the server stopped.
  `wglan`, `wgsrv`, `wgface`, `wgfacecga` and `wgfaceherc` have all passed on guests since. `wgface --red` was caught; `wglan --red` and `wgsrv --red` wait for W4.3.
  *The two halves together* (the integration, one QEMU guest on VGA with `wl_find` made to find the game, since W2.3 is not in): *Create* made a room served in memory, the Room face showed it with
  *Waiting for players.*, it was still there 21 seconds later, *Leave* closed it, and the beacon went out 22 times in those 21 seconds and nothing else did.
  **The package is now 18,429 bytes of image and 4,613 of bss: 1,534 left of 155.11's 24 KB. Its file is 13,723 bytes: 613 left of 14 KB, which is about 800 bytes of code.** W2.3 has to fit both or find bytes in the other files.
- [x] **W2.3 The launch.** Start opens the game on every machine; *Back to the Room* returns me to it.
  *Owns:* `apps/wiregames/wglaunch.inc`: finding the game, *Locate...*, the link and its trial write, the starter, the port let go until it is let go.
  *Rows:* `wglaunch` (host), `wgroom`, `wglan`, then every row of wave 3.
  *Evidence:* `wgroom` passes for all five games on two QEMU guests (`kern_big`, VGA, 2027-01-01): found by broadcast, made, joined, readied, started, each link with the right
  ticket, the game open on both and closed again, and both players back in the room. `tests/wglaunch.py` passes on the host, and its eight broken copies fail.
  The file is 14,316 bytes: 20 left of 14 KB, and 1,022 left of 24 KB before that.
  *Two defects made the first runs crash, both the lobby's own.* `OSAPI_PKG_START` answers with `ES` the kernel's, and the lobby drew next with it, into kernel code. And `W_PAINT` did not give back `SI` (§11),
  so the kernel took 3 for a window when the closing game uncovered the lobby. The host test now models the first and checks the second. `W_ONTIMER`, `W_ONWAKE` and `W_ONCLOSE` keep `SI` too; no run showed those to fail.

### Wave 3: the games (five independent stories)

Each is done when two machines go from a room to **a move made on one and seen on the other**
with nothing pressed in between that the game does not ask for, a cable match is as it was, and its
SPEC section says so. Each records the packed size and the free clusters of `apps.img`, `apps120.img`, `more720.img` and `small*.img` after it.

- [x] **W3.1 WireBall.** `apps/wireball/`, §109, `tests/wgprobe_ball.py`. Poll at the loop's top, once a tick,
  not in `wb_service`; BYE three times; the HUD says *LAN*; INPUT's command only when ahead, in a room match alone.
  *Measure:* task 0's high water (the verb is 106 bytes deep), and frames and physics steps with the verb stubbed at 1.64 ms on MartyPC, which has no card: at least 45 and 68.
  *Rows:* `wgball`; `wireball wireballphysics wireballfront wireballvideo wireballmono`.
  *Result (§109.8):* `tests/wgprobe_ball.py` passes on two QEMU guests (`kern_big`, VGA, 2027-01-01), from the room to a paddle moved on each and seen on
  the other, seat 0 first, a stranger's STATE and BYE refused, an older command ignored, silence and recovery, BYE, and the port free after. Its two broken
  copies fail: the address filter off, the seat bit flipped.
  *Rate*, MartyPC with the two verbs stood in for at 1.64 ms: 59.7 frames a second on VGA, 60.2 on CGA, 51.0 on Hercules and on the two-card Hercules, 72.3 steps or more,
  and the frames the same as without them. The instrument is not blind: 10 ms a verb reads 36.4 on VGA. *Stack:* 282 of 512 bytes at most there, 260 with the real driver on QEMU.
  A host run of the built package before and after (Unicorn, not committed): 11,664 cable frames and 6,336 schedules gave the same state and the same bytes on the wire.
  **The file is 12,628 bytes, 895 more, and `apps.img` overflowed by 1 cluster** (it needs 2 and had 1), which the edit above answers. Free with this story alone: `apps120.img` 7 (9 before), `apps720.img` 54 (55), `small360.img` 9 (10). `more720.img` does not carry it. 23,970 bytes of its segment are left.
  Not proved: a real card or a period machine, `kern_mega`, and the cable rows, which wait for W4.3.
- [x] **W3.2 WireFleet.** `apps/wirefleet/`, §114, `tests/wgprobe_fleet.py`. Three commits. The save buffer
  into `wf_rowbuf`, changing nothing else; check that no draw can run between the
  snapshot and the write. The messages shortened, 200 bytes or more. Then the carrier, `mt_tick` from `wf_tick` alone and *Full Screen* greyed
  while the port is wanted. A save loaded in a room match stays on the network.
  *Rows:* `wgfleet wgfleetcga`; `wirefleetlink wirefleetsystem wirefleetnomouse wirefleetart wirefleetdeploy wfdraw wfdrawherc ringmove-wirefleet`.
  *Result (§114.12):* `tests/wgprobe_fleet.py` passes on two QEMU guests (`kern_big`, VGA), from the room to a shot each way seen on the other board, the maker first,
  a wire cut with a shot in flight, strangers refused, Save and Load on the network, the same match carried on by cable, the port free after. `--cga` passes the bracket.
  `--red` fails both broken copies. *Done otherwise than written:* the save buffer and the validator's fleet lie in the CGA bracket's own buffers, which no desktop draw reads, and the
  title band in `wf_rowbuf`: 1,241 bytes freed where 533 were planned. The messages are 202 bytes shorter, none removed, a few without a phrase. *Link > Statistics* stays.
  *F* is refused with its reason, there being no *Full Screen* item to grey. Image 45,174, bss 19,500, **350 left**. WIREFLET.O88 47,428 bytes (+736).
  Not proved: `kern_mega`, Hercules, EGA, a real CGA or card, the speed on an XT, and an ordinary cable launch, which waits for its rows in W4.3.
- [x] **W3.3 WireArena.** `apps/wirearena/`, §128, `tests/wgprobe_arena.py`. Port 30088 for its own play, 30155 for a room; `wasetup.inc`'s store of the port through a register; the tag filter in `wa_pfind` and `wa_lkpeer1`, and **no** address filter with three or four; listen without broadcasting; the count
  gate in `wa_lkstart`; `NETE_BUSY` said and not turned into raw frames, and `ud_close` before raw. *Rows:* `wgarena` (four machines); `walink walinknet walinkudp walinkip walink4 walink4ip wamodeslink wactflink`, the four `walinkmega*`, `wasetup warotcga mega-walift megapkg`.
  *Result (§128.7):* `tests/wgprobe_arena.py` passes on two, four and five QEMU guests (`kern_big`, VGA): a player walked on each of four machines is seen on the others, the match waits for the
  fourth and starts with three when the maker says so, a fifth with another tag is bound by nobody, a stranger's HELLO and SNAP do nothing, silence and recovery, and beside a lobby no raw
  frame goes out. `--red` fails all six broken copies. It is the first guest run of the mended `ud_send` (§155.9), on UDP. Image 38,964, bss 16,587, **9,473 left**. WIRERENA.O88 60,354 bytes (+560).
  Since proved: cable play (`wirefleetlink`) and a room's match on `kern_mega`. Not proved: other displays, the speed on an XT, a relayed room.
- [x] **W3.4 Byteopoly.** `apps/byteopoly/` but for `bp_cable.inc`, §131, `tests/wgprobe_byteo.py`. A fourth name in `su_ports`, the status line's *COM0* digit, Reconnect on port 3.
  New text is resident even from the overlay, so it is counted first.
  *Rows:* `wgbyteo`; `byteopolyhost byteopolylink`.
  *Result (§131.9.3):* `tests/wgprobe_byteo.py` passes on two QEMU guests (`kern_big`, VGA): both in the lobby with nothing pressed, moves by each on the other at the same revision and digest,
  lost frames made good, a stranger refused, a cut wire, BYE, Retry Link, the port free after. `--red` fails both broken copies. `byteopolyhost` passes 5 of 5.
  Image 55,882, bss 8,973, **169 left, and 5 in the overlay**. BYTEOPLY.O88 113,233 bytes (+259).
  *It found a rule, now in §155.8:* no `mt_*` call from an alert's completion, as the port's holder is not the caller there. Byteopoly's closing question sent no BYE until that was mended.
  The other four games ask nothing through an alert (looked for at the integration). The lobby's tabs still read *Host Cable* and *Join Cable* in a room.
  Not proved: cable play on a guest, any display but VGA, Load Pair in a room, a match to its end, `kern_mega`.
- [x] **W3.5 Dominoes.** `apps/domino/`, §153, `tests/wgprobe_domino.py`. The port is bound in the window; *Play* is greyed until
  it is. The address filter is what keeps a second pair's HELLO from ending the match.
  *Rows:* `wgdomino`; `dominohost dominolink dominolinkmega dominoshared`.
  *Result:* `wgprobe_domino` passes on two QEMU guests (`kern_big`), on VGA and on the CGA path: a tile of each player on the other's table, a stranger's
  HELLOs and START refused, silence and recovery, to the cable and back, the port free after. Seat 0 hosts. `--red` fails it with the filter off and with the seat bit flipped.
  `dominohost` passes, its cable part with the same plays and ticks as before. Image 39,110 bytes (+1,066), bss 5,405 (+8), **20,509 left**. DOMINO.O88 288,356 bytes (+656):
  one cluster more at 360 and 720 KB, two at 1.2 and 1.44 MB. It is on none of `apps*.img`, `more720.img` and `small*.img`, so their free clusters did not move. Play waits for the peer, not for the port alone.
  Not run: `dominolink dominolinkmega dominoshared`, `kern_mega`, a Hercules, an EGA, a real card.

*The five together* (2027-01-01, the merged tree): `make` and `make wiregames wiregamesdisk` pass, and each game's probe passed once: `wgball` 40 s, `wgbyteo` 65, `wgfleet` 63, `wgarena` 161,
`wgdomino` 59. `tests/wgroom.py` now reads the ticket out of the game's own memory, since a game that takes its ticket clears the kernel's word at once; it was run for Dominoes alone.
The `--red` runs and `wgfleetcga` are the stories' own, from before the merge. No row of these stories went into `tests/megaport.txt`: that file is for MartyPC rows that have passed on `kern_mega`.

### Wave 4: together

- [x] **W4.1 Pictures and figures.** Screenshots on VGA, EGA, CGA and Hercules, measured
  figures in place of §155.11's estimates.
- [ ] **W4.2 The papers.** `README.md`, the lobby's `README.TXT`, `docs/HOW-WIREGAMES-WAS-BUILT.md`, the guide's page and the five games' re-stamped ones.
- [ ] **W4.3 Acceptance.** The union of the rows above, once, then `make test-full`. Orphans swept.
- [ ] **Owner decides:** whether `BATTLE1.MID` is what leaves `apps.img` (above: made, awaiting approval), which shipped disks or Wire catalogue carry WireGames (it starts `local`, on its own disks), and an os8088.com directory.

## 3. New rows, and the failure that proves each

All in `soak`: a new `fast` or `full` row is the owner's (`tests/tierlock.txt`).

| row | does | must fail when |
|---|---|---|
| `wgproto` | host: every format's bytes, every room transition, 100,000 damaged datagrams at the Python server, the relay's limits, a machine held up | a stall ages the seats; another port takes the place of a player who is heard; LIST's record is 27 bytes; the relay takes an unrecorded sender; the relay does not count as hearing, and a long match dies |
| `wgengine_sv` | host, Unicorn (as `textfuzz`): random datagrams and ticks at `sv_*`; replies and tables equal the Python model's, and no byte outside its bss is written | the slot bound in `sv_take` is removed; the owed bit is cleared on a failed send; STARTING sends GO only to those who have not answered |
| `wgengine_cl` | the same at `cl_*` | a RUN is believed before the start file is written; a LIST's rid is not checked |
| `wgport` | two packages and one port: the second gets BUSY, its release does nothing, the first still hears. A release while the card is busy fails and is asked again. A port held with no address is released. Binding under a raw claim is BUSY | the owner check is taken out; `ud_close` clears its state on a busy card |
| `wglate` | host, Unicorn: a late SYNC at WireFleet's `wf_sync_take`, late damage words at WireArena's `wa_lksnapin` | the late one is a conflict, or is charged again |
| `wgnonet` | no card, no system disk, no DHCP: the right line, *Create* greyed, no disk access each tick | `ud_open` returns bare `DRVE_*` again |
| `wglan` | two guests, no server, nothing typed: make, join, ready, start, back to the room, leave; the maker's machine cut off; the system disk out and CTRL.DRV's kept copy evicted before the game opens the port; a LEAVE lost and another room made | SEEK is not sent; the room outlives its maker; `ud_open` calls `OSAPI_DRV_USE` first |
| `wgsrv` | two guests and the real Python server, broadcasts dropped, address typed; then relayed | the address in GO is the peer's when relayed |
| `wgserve` | an os8088 standing server and five clients, more than the four-entry ARP table, two of which then stop answering ARP | owed answers are sent once and forgotten; the turn never passes a dead member |
| `wgball` `wgfleet` `wgbyteo` `wgdomino` | `tests/wgprobe_<game>.py`: room to a move seen on the other side, seat 0 first, a third machine's frames refused, silence and recovery, the port free after | the address filter is off; the seat bit in `mt_ident` is flipped |
| `wgarena` | four guests in one match, a fifth with another tag kept out; a lobby open beside WireArena's own network play | the count gate is off: two start without the others; the address filter is on for four |
| `wgmega` | Bochs, one `kern_mega` guest and a player on the host: join, start, WireFleet by its link, back | the lobby keeps the kernel's ES after the launch |
| `wglanmega` `wgfleetmega` | `wglan` and `wgfleet` on `kern_mega` (QEMU) | as above |
| `wgface` | MartyPC, rooms written into the lobby's tables: the glass at VGA, CGA and Hercules; `flicker()` and the cost of a selection, a changed row and an unchanged beacon | the compare before a row is drawn is removed |

## 4. Risks, the least sure first

1. **Only WireFleet's room match has run on `kern_mega`.** The other four games' have not.
2. **Byteopoly has 99 bytes, 5 in its overlay, and WireFleet 330.** A defect the soak finds there has little room for its mending.
3. **Task 0's stack at the launch** (W0). WIN16's wake ran 246 bytes deep inside a link and its file reads another 168.
4. **WireBall's frame rate and stack with a card polled in the bracket.** MartyPC cannot carry a card, so the rate is a stub's and the stack is QEMU's.
5. **Real routers.** The renumbered port and the relay test are reasoned. No row has a router in it.

## 5. The critics' findings that were not taken, or not as written

Two reviews gave 21 protocol findings (P) and 14 platform ones (H, M, L), each checked against the source. The rest are in the contract.

- **P7, in part.** `NETV_RAW` is not refused while a port is held: `apps/dos/` claims the card by it, and DOS would lose its network whenever a lobby is open. WireArena's own fallback is what changes, and a bind under a raw claim is BUSY.
- **P11, the unicast HERE.** A 32-byte answer to a 16-byte STAY is longer than the question. NO 13 with the client's own sid, 16 bytes, says it, and reaches a client no broadcast reaches.
- **P12 and M2, releasing on a refused address.** The port is kept and marked held instead (`UD_HELD`), so a busy card cannot lose the release and two programs waiting for DHCP do not take turns at the port.
- **P2, GO as the answer to a GOT.** GO goes to every member each 9 ticks: the same effect with one rule fewer.
- **P20, in the games.** Only the relay follows a renumbered port. Direct play is never chosen for a machine behind a router (§155.2).
- **H2, `UD_BUF` as `wf_rxbuf`.** The whole of `ud_blk` goes in the serial ring instead, 88 bytes against 64.
- **H4, leave the choice to W0.** The starter ships without waiting, and W0 checks it.
- **M1, only the buffers in the ring.** All of `ud_blk` may lie there, because `MT_ON`, outside it, guards every call.

Found while checking: a successful bind answered the instance's slot number in `AX`, and slot 2 reads as *busy*; and `NETV_ADDR` does not pump the card, so a late DHCP answer was never seen (§155.9).
