# Floppy Flipper: is the table file's storage format optimal?

A measurement of one tree (`floppy-flipper` at 9e853e57a, 2026-12-22), asked
for by the owner. Host only: every size below is a real compression of the
shipped chunks' bytes with `tools/os88lz.py`. The load-time effects are
ESTIMATES from the load breakdown measured earlier (FLIPPER-SPEC 20 and 33),
not new runs.

## What the file does today

`EVENTHZN.FFT` is 284,497 bytes: 278 of the 360KB disk's 354 clusters.

- A head of 19,662 bytes, stored raw, read in one call: the directory and
  every small chunk.
- 17 large chunks, each an LZ4 stream from the OS's own packer, which parses
  optimally. 652,868 bytes unpack from 258,015 stored (40%).
- Each large chunk starts on a 1KB boundary, because a sequential read
  starts on a cluster. That padding is 6,824 bytes.
- One file carries all three cards. A machine reads the head, the shared
  chunks and its own card's, and nothing else.

| who it is for | stored bytes |
|---|---|
| head (all) | 19,662 |
| shared: clips 17,945, two collision maps 17,198 | 35,143 |
| VGA only: ball 12,212, table art 83,592, pose art 20,595 | 116,399 |
| CGA only: ball 5,912, art 20,880, poses 8,798 | 35,590 |
| Hercules only: ball 10,350, art and clips 47,565, poses 12,968 | 70,883 |
| padding | 6,824 |

## The answer

No. Two changes keep the same decoder and take about 48KB (17%) off the
file, and one of them should also load faster. A stronger packer would take
more off the disk and add about ten seconds to a VGA load.

## 1. VGA art is stored in plane order; pixel order packs 29% to 39% smaller

The VGA chunks hold each band as four planes one after another, which is the
order the card wants and the order that hides a picture's repetition from a
byte-wise packer. The same bytes in pixel order, same packer:

| chunk | unpacked | plane order (now) | pixel order |
|---|---|---|---|
| table, lines 0-149 | 48,000 | 22,233 | 15,855 |
| table, lines 150-299 | 48,000 | 21,205 | 15,337 |
| table, lines 300-449 | 48,000 | 24,313 | 17,826 |
| table, lines 450-599 | 48,000 | 15,841 | 10,252 |
| poses | 43,200 | 12,488 | 7,598 |
| side art | 23,040 | 8,107 | 4,906 |
| total | 258,240 | 104,187 | 71,774 |

**32,413 bytes off the file, and off what a VGA machine reads** (151.5KB
after the head becomes about 119KB).

The cost is in the upload: the game must deal each band's pixels out to the
four planes instead of copying a plane at a time. Estimated at 13 more
clocks a byte over `rep movsb`, about 0.7 s for all six chunks. The saving
is about 63 sectors of reading: 1.0 s by the controller's transfer time
alone (16 ms a sector, FLIPPER-SPEC 20) and up to 2.3 s at the load's
average rate. So a VGA load should come out between a little and 1.5 s
faster. [estimate; to be measured when built]

Tried and worse: XOR of each row with the row above (plane order 86,109;
pixel order 70,810, against 59,270 unfiltered for the four table bands), and
planes interleaved a row at a time (83,112).

## 2. The clips are on the disk twice

The Hercules has no memory claim to spare, so its clips ride its first
picture chunk: 21,571 bytes, 15,827 stored. They are the shared clip chunk's
(26,372 bytes, 17,945 stored) less the tilt clip. If the Hercules read the
shared chunk into the same place, **15.8KB comes off the file**. It needs the
picture's two bands to part at line 472 or before (they part at 488; the
shared blob is 4.8KB bigger and the claim holds 64,256), and a line with no
sprite across it has to exist there. Not checked.

## 3. Padding

6,824 bytes. Some of it would go if a card's small chunks (its ball, its
poses) were joined to a neighbour, at the price of a merged read, which
FLIPPER-SPEC 33 already looked at and put off. Small; last.

## 4. A stronger packer

| packer | large chunks, stored | against now | decode |
|---|---|---|---|
| LZ4, the OS's (now) | 258,015 | | 50.6 clocks a byte |
| LZB, the OS's other format | 213,177 | -44.8KB | about four times LZ4 |
| zlib level 9 (a bound; no decoder here) | 199,789 | -58.2KB | |
| LZMA (a bound; not practical on this machine) | 167,788 | -90.2KB | |

LZB is already in the OS, so it costs no code. On VGA it would take about
26KB off the reads (0.4 to 1 s) and add about 11.7 s of unpacking to a load
that is 19 s today, since unpacking is 3.9 s of it. It is a way to buy disk
space with load time and nothing else. Not recommended while the table fits.

## 5. The rest, for the record

- **Table art by card**: VGA 192,000 bytes to 83,592 (44%) now and 59,270
  (31%) in pixel order; CGA 48,000 to 20,880 (44%); Hercules 74,880 to
  31,738 (42%).
- **The VGA ball: 28,536 to 12,212**, where LZMA reaches 6,208. That gap says
  the chunk's layout has structure LZ4 cannot see. Not looked into.
- **Collision maps: 119,938 to 17,198 (14%).** Fine.

## If 1 and 2 are done

About 236KB: 231 clusters where it is 278. The game disk at 360KB would
stand near 270 of 354. A second table still does not fit on a 360KB disk
beside the first; it does on every larger disk.
