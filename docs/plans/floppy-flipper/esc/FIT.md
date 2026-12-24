# ESCAPEMENT and the game on one 360KB floppy

What was measured, what was chosen, what is left. How it works now is `docs/FLIPPER-SPEC.md` 117.

**The bar.** A 360KB disk has 354 clusters of 1KB, one of them `FLIPPER.CFG`'s. Before: the table 318, the
game 78, two folders and the directory 4: 400. So 47 had to go, better 55. A 320KB disk (8 sectors a track) has
315.

**The measure** is the owner's: 20KB of disk is worth a second of a launch (102.2). Reading a byte
less is time too, 65 to 105 microseconds a byte measured, so a byte saved may cost some 640 clocks of
unpacking and is still a gain.

## 1. The packers, on every chunk of the table

Bytes, each chunk by rows or by columns as it packs smaller; host tools. LZMA is there as what a
packer can do at all: it would take minutes on an 8088.

| | unpacked | LZ4 (was) | LZB | deflate | **ffpack** | LZMA |
|---|---|---|---|---|---|---|
| the VGA's picture, six chunks | 254,400 | 104,607 | 84,330 | 79,755 | **70,710** | 70,486 |
| its ball and its colours | 73,218 | 31,454 | 24,964 | 23,035 | **21,788** | 17,804 |
| the Hercules's | 182,934 | 63,767 | 54,081 | 51,211 | **48,797** | 45,299 |
| the CGA's | 119,894 | 43,706 | 35,693 | 33,239 | **31,530** | 28,807 |
| the clips and pages | 29,136 | 22,555 | 18,793 | 17,853 | **18,271** | 16,271 |
| the map, with the sound | 76,488 | 15,422 | 12,524 | 11,815 | **11,288** | 9,245 |
| the code and the head | 32,132 | 24,768 | 21,767 | 20,859 | **21,557** | 18,477 |
| help | 3,740 | 2,809 | 2,285 | 2,132 | **2,156** | 2,088 |
| the window's pictures | 20,320 | 14,994 | 13,634 | 12,441 | **11,733** | 10,946 |
| all of it | 792,262 | 324,082 | 268,071 | 252,340 | **237,830** | 219,423 |
| clocks an unpacked byte on an 8088 | | 55 | about 200 | not built | **73 to 140, 95 in the mean** | |

**Why it beats deflate.** In a painted, dithered picture nearly every match is one of some sixty offsets: 2
(the dither), 320 (the line above), 640, 642, 322 ... Each has a Huffman code of its own, 3 to 8 bits, where
deflate writes a class and up to 13 bits more and LZ4 writes 16. Without that list the first band of the picture
is 15,735 bytes, with 32 offsets 14,493, with 128 14,319 (entropy codes of no length limit).

## 2. What else was tried on the picture

First band, 51,200 bytes, unless it says otherwise.

| | bytes | |
|---|---|---|
| LZ4 / LZMA | 21,690 / 14,885 | |
| literals as four bits, one of the 15 last seen behind the byte before (no Huffman) | 18,512 | as fast as LZ4; the first thing that would have reached 47. Small on everything but the VGA's picture |
| each pixel by the one to its left, or the two (adaptive, no matches), the whole picture | 71,492 / 63,972 | against 69,000 with matches: no gain, and a multiply a pixel |
| stored by columns | 15,435 | against 14,751 by rows; so in every band but one of twelve |
| stored as four planes | 18,713 | the upload would be 18 clocks a byte faster, which is worth 1,700 bytes; it costs 4,000 |
| codes of 12 bits and not 8 | 1 to 2% less | a second table to look in |
| the literals' codes chosen by what stands before them (4 tables) | 2% less | 1.5KB more tables, and each made at each chunk |
| a code for a length and its offset together | 0.5% less time, 1% more bytes | |
| the calls made absolute before packing (E8) | 0 to 156 bytes a program | |

## 3. What a launch could make instead of read

None is needed now. The bytes are as `ffpack` has them.

| | off the file | cost |
|---|---|---|
| the sines' one quarter in place of four | 1.4KB | 45 bytes of the spine, 10 ms |
| the ball's 128 turned frames from its texture, a pole and a light | at most 11KB on the VGA, 4 and 5 on the small cards | reckoned, not built: 27,000 pixels at 150 to 200 clocks and up, 1 s or more; some 600 bytes and the texture; the small cards' frames are dithered by hand-chosen rules and would not come out byte for byte |
| the map from its walls | at most 3.9KB: the rest of its chunk is the sound | a polygon filler, and the map must be the model's to the cell |
| the regions grid | 0.35KB each | |

## 4. The plan, and what came of it

| step | clusters of 354, ESCAPEMENT and the game | |
|---|---|---|
| before | 400 | LZ4 throughout |
| the table's chunks by `ffpack` | 311 | -89 |
| the packer told the unpacker's real clocks (fewer, longer matches) | 315 | +4, and 1.2 s off a VGA's unpacking |
| the game's five parts by it too | 310 | -5 |
| a tail as long as a symbol, so that a damaged stream reads nothing past its end | 311 | +1 |
| the engine and the table as they are since (30e7d26f8) | 313 | +2 |
| ...the plunger that moves, the march, the Reload work (7f172710f; 405 by LZ4) | 317 | +4 |

So the 47 and the 55 are passed by the first step, and nothing was taken from the player: 37 clusters are free, one
of them `FLIPPER.CFG`'s. A 320KB disk's 315 are two too few now; `tools/os88disk.py` makes no such disk, and none was
added. Event Horizon's disk stands at 252 and 640K's at 250, and
all three tables with the game are 661 of a 720KB disk's 713 (`flipper3-720.img`).

## 5. After it landed

- **The motor.** With longer unpacking the disk's motor stopped between two reads, a second each on an XT of 1986. Mended
  (`FLIPPER-SPEC.md` 117.8): 640K on that machine 26.9 s, 23.7 with the mend, 23.6 by LZ4.
- **Offered, not taken: the game's five parts back to LZ4.** They are unpacked by a launch only when Enter comes before the window has
  made them ready, and `ffpack` takes some 0.7 s more for them there than LZ4 did, for 0.3 s less of reading: LZ4 would give back about 0.4 s at
  once (reckoned, not measured), nothing when ready, on every card. It would cost 5 clusters on every disk. The launches it is about are the CGA's,
  at once: Event Horizon 14.7 s for 13.8 by LZ4, 640K 14.1 for 12.8 (86Box, a 5150). The owner's 20KB a second would just allow it; the
  room is worth more to the tables to come.
