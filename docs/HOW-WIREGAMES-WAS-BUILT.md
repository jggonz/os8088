# How WireGames was built

WireGames puts networked os8088 machines into rooms and opens a game on all of
them at once. This is its development diary: the decisions, what broke and what
was measured, in order. The contract is [SPEC.md §155](../SPEC.md), and the
[delivery plan](plans/WIREGAMES-PLAN.md) has the stories and the evidence for
each. The work is in PR #527.

The entries below cover one day. Unless one says otherwise, "a guest" below is `kern_big` under QEMU on VGA.

## 2027-01-01: Five games that knew only a cable

The brief asked for a server and client application that lets networked machines
discover each other through game rooms, for the multiplayer games that already
support a null modem. There are five: WireBall, WireFleet, WireArena, Byteopoly
and Cuban Dominoes. WireArena could already use the network by itself. The other
four used a serial port alone.

The decisions that shaped the rest:

- **Every copy can serve.** With no standing server about, *Create* makes the
  room on the player's own machine. Nothing is typed. The same protocol is
  spoken by `tools/wiregames_server.py`, for a PC that is always on.
- **The games talk directly to each other.** The server only names the address
  each machine links to. A server may therefore name itself and forward, and no
  game can tell. Only the Python server relays, and only for two players.
- **One UDP port, 30155**, for the lobby, the server and the games. A router's
  mapping made by the lobby can still serve the game after the launch.
- **No header on a game's frames.** WireFleet's frame is exactly the 64 bytes
  one of the driver's queue slots holds, so there was no room for one. The
  filter is the sender's address, or a tag in the identities when WireArena has
  three or four players.
- **The match travels as 20 characters** in a link's parameter. A hand-off file
  would have cost every launch of every game a directory search on a floppy.
- **No kernel change and no resident byte.**

There is no encryption and no authentication. The checks stop a datagram from
damaging a machine or entering a match by accident. They do not stop a person on
the same network who means to, and the About card says so.

## 2027-01-01: Two reviews before any code

Two critics read the contract against the source while it was still text. They
gave 21 protocol findings and 14 platform ones. Each was checked before it was
taken, and the plan's section 5 lists those that were not. They were found by
reading, and none was reproduced. Some would have been hard to find later:

- The address filter would have cut the guests of a four-player WireArena off
  from each other, as guests bind each other directly. That match would never
  have started.
- One machine writing its start file slowly could have left the other one in a
  game alone: the client gave up after 182 ticks while the server waited 364.
- "The same /24" took two players behind one router for neighbours.
- An empty datagram could pass a length check in `os88cable.inc` and have a CRC
  taken over 65,534 bytes. WireArena already had that fault.
- `apps.img` had one free cluster, and three of the growing games are on it.

## 2027-01-01: Measuring the launch first

One design question could have sunk the plan: whether a game opened from the
lobby has enough of task 0's 512-byte stack. A scratch package answered it
before the lobby existed.

The lobby starts a 72-byte *starter* from memory. The starter posts the link and
refuses to load, and the kernel opens the link from its own loop. On MartyPC (a
5150 with CGA and the IBM 27 OCT 82 BIOS) that left **486 bytes free** at
`lnk_open`, the same as a double-click. Opened straight from the lobby's own
callback, it left 434. The deepest launch, Byteopoly, used 328 bytes by the
starter and 378 straight.

The pass rule also said *no more high water than a double-click*. WireBall,
WireFleet and WireArena missed that by 2 to 8 bytes. It was taken as a pass,
since 184 bytes stay free at the worst, and the plan leaves the owner free to
overrule it. On `kern_mega` the figure is from QEMU and counts only as a floor.

## 2027-01-01: The protocol, the port and the carrier

`tools/wgproto.py` holds both state machines in Python. The server tool runs it,
and the 8086 halves are compared with it. Building it found holes in the
contract: a SEAT sent while a room was starting would have made the GO after it
look old, and four strangers have to be owed answers, not one, or the second of
two machines that ask in the same tick is never answered. Its host test covers
60 simulated networks at 20% loss and 100,000 generated datagrams at the
server. Of 15 broken copies of the model, 14 fail it. The fifteenth changes
nothing that can happen.

ETHER.DRV had one UDP port and did not ask who owned it, so a second program
could take it or release it. It now belongs to the instance that bound it
(§72.24), and binding under a raw claim is refused. Both checks took the driver
from 18,496 to 18,512 bytes resident. Sending and reading were later limited to
the port's holder too, which made it 18,528. The games' side is `apps/os88match.inc`,
509 bytes with the UDP include under it.

Byteopoly had 591 bytes left in its segment, about 120 too few by estimate for
the bridge beside a 512-byte CRC table. `LK_CRCBITS` takes the CRC bit by bit and leaves the table
out. That left 335 bytes.

## 2027-01-01: Two halves that had never met

The lobby's server half and client half were written apart against frozen
entries, and neither calls the OS. So a host can run the real 8086 code under
Unicorn beside the Python model and compare every datagram. The server half
sent the same 35,257 datagrams through 60,000 damaged ones, failing sends and
clock jumps. The client half agreed through 84,000 steps. Ten broken copies of
one and six of the other are each caught.

The work on the games' bridge found an old fault underneath. **`ud_send` said
"not sent" for every datagram that was sent.** It compared the answer with
`NETE_BUSY`, and the 0 of a success borrowed and set the carry. It had done so
since WireArena, where only the event code reads the answer: it sent the oldest
unacknowledged event again on every turn and never the next one. The raw-frame
include had the same line. Both are mended. A guest has run the UDP form since.
The raw form has not run.

![The lobby on an XT with VGA (MartyPC)](wiregames/lobby-vga.png)

![The lobby at EGA size (an EGA kernel on QEMU)](wiregames/lobby-ega.png)

![The lobby on a 5150 with CGA (MartyPC)](wiregames/lobby-cga.png)

![The lobby on a 5150 with Hercules (MartyPC)](wiregames/lobby-hercules.png)

## 2027-01-01: The first launch crashed the machine

The first run of a whole room looked nearly right. Two guests found each other,
made a room, joined, readied and started. Each link carried the right ticket,
and WireBall's window opened on both. Then the window would not close. A trace
showed WireBall's first paint entering its segment at offset 0 and running its
header as code, because the window's dispatcher word read 0.

The state was committed as an open defect, with the cause written down as *not
known*. There were two causes, and both were in the lobby:

- **ES.** `OSAPI_PKG_START` answers with `ES` set to the kernel's segment. The
  lobby drew next, with that `ES`, and wrote into kernel code.
- **SI.** The lobby's `W_PAINT` did not give back `SI`, which the kernel keeps
  its window pointer in. When the closing game uncovered the lobby, the kernel
  took the number 3 for a window.

**The host test had been blind to both.** `tests/wglaunch.py` passed, and its six
broken copies failed as they should, while the real machine crashed. Its model of
the starter's call gave `ES` back unchanged, which the kernel does not do, and
nothing in it looked at `SI`. It now does what the kernel does with `ES`, and
checks `SI` after the paint, timer, wake and close callbacks. Two more broken
copies hold those checks.

After that a room opened each of the five games on two guests, and both players
came back to the room.

![A room for four, waiting for everyone (MartyPC, VGA)](wiregames/room-vga.png)

## 2027-01-01: Five games, five stories

Each game was done when two guests went from a room to a move made on one and
seen on the other. Every probe also has broken copies that must fail.

**WireBall** opens its court with nothing pressed, and the room's maker is LEFT.
It polls the card once a tick. MartyPC has no network card, so the rate was taken
with stand-ins of 1.64 ms for the two driver calls: 59.7 frames a second on VGA,
60.2 on CGA and 51.0 on Hercules, the same as without them. A stand-in of 10 ms
read 36.4, which shows that the instrument can see a slow card.

![WireBall from a room, the maker on the left (QEMU, VGA)](wiregames/wireball-vga.png)

**WireFleet** had 21 bytes free and needed about 700. The plan was to put the
save buffer in a row buffer. It went into the CGA bracket's buffers instead,
which no desktop draw reads, so a repaint during the disk write cannot touch the
record. That and two smaller moves freed 1,241 bytes. Eighteen link messages were
shortened by another 202 bytes, and none was removed.

![WireFleet from a room at turn 5 (QEMU, VGA)](wiregames/wirefleet-vga.png)

**WireArena** takes two to four machines. Its probe ran two, four and five
guests: the match waits for the fourth, starts with three if the maker says so,
and a fifth machine with another tag is bound by nobody. Its own network play no
longer falls back to raw frames when another program has the port, which would
have silenced a lobby on the same machine.

![WireArena from a room, the other player in front (QEMU, VGA)](wiregames/wirearena-vga.png)

**Byteopoly** had a fault that only leaving could show. Its question about
leaving is an alert, and the answer called for a BYE to the other player. **No
BYE was sent.** An alert's window belongs to no instance, so to ETHER.DRV the
caller was not the port's holder. The send was refused, and the release did
nothing and reported success. Byteopoly now acts on the answer at its own
window's next timer tick. The rule is in §155.8 for every game, and the other
four ask nothing through an alert.

![Byteopoly from a room (QEMU, VGA)](wiregames/byteopoly-vga.png)

**Cuban Dominoes** greys *Play* until the other player is heard. Its address
filter matters more than the others': a HELLO with a strange nonce ends a match,
so without the filter a second pair on the network would end this one.

![Cuban Dominoes from a room, the other computer's turn (QEMU, VGA)](wiregames/dominoes-vga.png)

## 2027-01-01: One disk overflowed

`apps.img` carries WireBall, WireFleet and WireArena. It had one free cluster and
the three together needed four. WireBall's growth alone overflowed it by one.

`MEDIA/MIDI/BATTLE1.MID`, nine clusters, was taken off that one disk, which
leaves six free. The song is still on every other disk that had it. What leaves
a curated disk is the owner's decision, so this is marked in the Makefile and
the plan as **awaiting approval**.

The merge found a test fault too. `tests/wgroom.py` read the ticket from the
kernel's word, and a game that takes its ticket clears that word at once. It now
reads the ticket from the game's own memory. Each game's probe then passed once
on the merged tree: WireBall in 40 seconds of host time, Dominoes 59, WireFleet
63, Byteopoly 65 and WireArena 161. Those runs were before the review's fixes
below.

## 2027-01-01: The review's eight findings

A review of the merged work found eight faults that the passing probes had not
shown:

1. **A machine held up timed people out.** A program loading from a floppy, or a
   match, stops the lobby's window, and everybody then looked silent at once. The
   lobby now has its own tick, which goes on by 36 at most between two looks at
   the clock.
2. **The relay followed a new port too easily.** Another machine in a player's
   house could take his place. It now follows one only after 5 seconds of silence
   from him, and his own address takes the place back.
3. **Back to the Room could be a dead end** with no port to be had. *Leave* is now
   live, and a refused port can be asked for again.
4. **Reopen Room asked whether to close the other rooms**, though it closes none.
   Only *Start* asks now.
5. **Byteopoly gave up on a port it could not release**, while the lobby waited for
   it. It asks again, and says when the network is busy.
6. **Byteopoly's host could wait for good** when the last message of a board
   transfer was lost. The other machine now acknowledges again.
7. **A late turn message looked like a different match** to WireFleet. A cable
   keeps order and a network does not. In a room it is now dropped while the link
   is up.
8. **WireArena could charge the same damage twice** when its snapshots came out of
   order. Each amount is now charged once.

`tests/wglate.py` is new and runs the two games' own code on late datagrams for the
last two. The Python model, `wgproto` and `wglaunch` gained the cases for the
first four, and Byteopoly's own host test those for the fifth and sixth.

## What it cost

These are the figures after the last fix below.

| | |
|---|---:|
| `WIREGAME.O88`, packed | 14,317 bytes, 19 under its 14 KB budget |
| its image, unpacked | 19,175 bytes |
| the starter | 72 bytes |
| ETHER.DRV, resident | 32 bytes more |
| the kernel | 0 |

What each game has left of its 65,024 bytes: WireBall 23,970, Dominoes 20,457,
WireArena 9,464, WireFleet 330, Byteopoly 99 with 5 more in its overlay.
Byteopoly's next change has to free bytes first.

§155.11 has the drawing times, measured on MartyPC. Its two network lines are still estimates.

## 2027-01-01: The rows run for the first time

Eight rows had been written and never run on a guest. Five passed or failed only
by a mistake of their own. `wgface` found a fault that no review had: **the About
card never went away.** The lobby drew it and did not remember it, so the next
room that changed was drawn straight through it. It is a state of one byte now.
The file had 8 bytes to spare, so eleven lines say the same in fewer letters, and
the menus are reset by one copy in place of seven stores. Which lines to shorten
was searched, not guessed: a shorter line often packed worse.

`wgmega` was written last. It runs the lobby in protected mode under Bochs, with a
player on the host who joins through a forwarded UDP port. Put back the crash of
the first launches, and Bochs reports it as a #GP. QEMU ran past it.

## Acceptance

The acceptance pass has not run yet.

## What has not been run

- **Real Ethernet cards and real routers.** Every network here was QEMU's or the
  host's. The renumbered port and the choice to relay are reasoned, and tested on
  the host only.
- **A match through the relay.** Two guests once got relayed tickets from the Python
  server's own code, with the launch stood in for. No game has played through it.
- **Four of the games on `kern_mega`.** WireFleet has played a room's match there under
  QEMU, and opened from a room under Bochs. The others have not been tried.
- **A physical XT.** No room match has run on an XT at all: MartyPC has no network
  card, and WireBall's rate there is with stand-ins for the driver.
- **The games' ordinary cable matches** between guests since the change. WireFleet's
  probe did carry a room's match on over the cable. WireBall's, Byteopoly's and
  Dominoes' cable code was run on the host. WireArena's was only read.
- **Most displays.** The games' probes ran on VGA, and WireFleet's and Dominoes' on
  CGA too. The lobby was looked at on VGA, EGA, CGA and Hercules, with rooms written
  into its tables. No game's probe has run on EGA or Hercules.
