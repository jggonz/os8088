# ETHER-3COM-PLAN: one network driver, every card a backend; the 3Com EtherLink II and III

*COMPLETED 2026-12-04: merged to `elendilon`. What remains is field work
only - the 3c503 on a live coax segment (S8) and on a real XT (O4).*

*Opened 2026-12-03 at the owner's request. The contract is SPEC.md 72.25
(the slot), 72.26 (the 3c503) and 72.27 (the 3c509). This file holds the
stories, what was measured and what is still open.*

## The ask

> Implement support for 3com etherlink ii/iii cards; I have at least one of
> both to test with. At the same time, don't continue, and even slim down if
> possible, our "network driver disk space explosion" ... I don't want to just
> end up with "3com.drv" taking another 15k on disk. So, first, look into what
> we can share between all of these network drivers.

## What could be shared: the survey

| driver | on disk | stack | card code |
|---|---|---|---|
| `NET.DRV` (parallel cable, §62) | 3.5KB | none: the DOS end's `OS88NET.COM` runs it | the cable |
| `ETHER.DRV` (NE1000/NE2000) | 11,098 B | ~16KB image, ~10KB packed | ~1.1KB |
| `PCIETHER.DRV` (RTL8139) | 10,867 B | the same stack again | ~0.9KB |

`NET.DRV` shares nothing at run time. Its TCP/IP is on the DOS PC, and that
program already includes `inet.inc`, `tcp.inc`, `ethsock.inc` and
`ethstate.inc` as source. Both Ethernet drivers, though, were the same
~10KB of stack in front of about 1KB of card. A shared library file would
still have left one ~1KB driver per card, plus a loader for the library.
Instead the stack stays put and the CARD becomes the swappable part: one
`ETHER.DRV` carries every card as a backend, and the backends that are not
used are thrown away at attach (SPEC.md 72.25).

## Stories

- [x] **S1. The slot.** The stack calls `nic_*` at fixed addresses. A backend
  is assembled at the slot's address with `vstart`. The backends that are not
  in the slot are stored where the receive and transmit buffers live, are
  copied in and tried in turn, and the store is zeroed when a card answers.
  (`drivers/ether/nicslot.inc`)
- [x] **S2. The 8390 family as a backend** (`nic8390.inc`), with
  `ne2000.inc` unchanged except for three EtherLink II hooks.
- [x] **S3. PCIETHER.DRV retired as a file.** Its PCI layer and the RTL8139
  are the first backend (`drivers/pciether/nicpci.inc`). The kernel's PCI row
  (bit 11) loads `ETHER.DRV`, so a settings file that ticked it still works.
- [x] **S4. The 3c503** (`el2.inc`): PIO through the gate array's FIFO, the
  3Com PROM checked before anything is written, BNC/AUI chosen from carrier
  sense.
- [x] **S5. The 3c509 / 3c509B** (`el3.inc`): found through the ID port
  (Plug and Play put back to Wait for Key first), the MAC and base read from
  the EEPROM, window-1 FIFOs.
- [x] **S6. The ring rung per card**: `[eth_rcap]`, set by each backend's
  init, replaces `sk_cardcap`'s arithmetic over `[eth_word]`.
- [x] **S7. Gates and documentation**: t_drvmem, t_drvverb, catalog, guide
  page, abilock, abicompat, the `stknosave` row, tests/pciether.py,
  tests/ethernet.py (the rung follows the card), 86Box's
  `$OS88_86BOX_NIC`, and `box-ethernet@3c503` / `@3c509`.
- [ ] **S8. Field run on the owner's cards** (docs/FIELD-MACHINES.md): a
  3c503 and a 3c509 on real ISA, DHCP and a Browser page on each. The
  emulator runs below are 86Box's models of the cards, not the cards.
  **The 3c509 half is done** (2026-12-04): the owner's 3C509B-TPO on a 386
  under kern_mega receives, and the page reads `Buf 4K` - the 1:3
  partition and the middle rung hold on the real card (O3). The owner's
  3c503 is DETECTED on real ISA, but it is BNC-only and no coax segment
  was to hand, so its receive and transmit stay 86Box's evidence alone
  until one is.

## Measured (2026-12-03, this tree, PKGZ=lz4)

| | before | after |
|---|---|---|
| network drivers on a system disk | `ETHER.DRV` 11,098 + `PCIETHER.DRV` 10,867 = **21,965 B** | `ETHER.DRV` **12,987 B** |
| cards driven | NE1000, NE2000, RTL8139 | + 3c503, 3c509, 3c509B |
| `ETHER.DRV` image + bss in memory | 17,693 B | 17,936 + 416 B (`DRVM_IMG_ETH` 35 → 36) |
| Drivers-page price, ETHER row | 68 half-KB | 80 (now priced at the largest backend, the RTL8139's ring) |

Backend sizes: PCI + RTL8139 866 B, 3c509 610 B, 8390 family with the 3c503
1,724 B. The slot is 1,728 B. **The 3Com support is ~1.3KB of raw code** and
costs nothing on the disk as a separate file. The disk total went DOWN by
~9KB.

**Resident cost:** the slot holds the largest backend, so a machine with an
NE2000 keeps 1,728 bytes where it kept ~1,080 before: about +650 bytes while
the driver is loaded, and nothing when it is not. Trimming that is open (O2).

## Verified

Each row below was run once in this session:

| row | machine | result |
|---|---|---|
| `ethernet` | QEMU, kern_big, NE2000 | ok: DHCP, the browser's GET, the top rung (8192/4096), the pool freed |
| `pcibig` | QEMU, kern_big, RTL8139 through the PCI row | ok |
| `pciether` | QEMU, kern_mega, RTL8139 | ok: the image above 1MB |
| `box-ethernet-3c503` | 86Box mr286, 3c503 | ok: OUI 02608C, DHCP, GET, the middle rung (4096/2048) |
| `box-ethernet-3c509` | 86Box mr286, 3c509B | ok: OUI 0020AF from the EEPROM, DHCP, GET, the floor rung (1024/512) |
| `stknosave` | host | ok: 12 dropped saves hold |

A defect the emulator found: `el3_idrd` waited for the EEPROM by reading the
ID port, and on a 3c509 every read of that port shifts the word out by one
bit. The card was never found. The wait now reads port 61h.

## Open

- [x] **O1. The PCI row retired** (the owner, 2026-12-04: "no point in
  confusing people with an extra driver to tick"). Row 2 finds the RTL8139;
  `SYSTEM.CFG` bit 11 is read as row 2's at boot, never written. ~20
  resident bytes saved (text 39,376 -> 39,360, boot2 3,243 -> 3,239).
- [x] **O2. The slot's resident +650 B.** ACCEPTED as it stands (the
  owner, 2026-12-04: "probably fine, for the combo network driver"). Kept
  for the record: Options: order the store so that the
  smallest backend that answers is not padded to the slot, or shrink the
  heap claim after attach to the chosen backend's `NICJ_LEN`. The second
  needs the slot moved to the END of the resident image.
- [x] **O3. 3c509B middle rung** (the owner asked, 2026-12-04, if the 1KB
  floor would bottleneck - it does: ~7 KB/s against ~29, SPEC.md 72.13).
  `el3_init` sets the RAM partition TX:RX 1:3 and caps the rung from
  RxFree: 6KB receive gives the middle rung on a 3c509B. Real-card check
  is S8's.
- [x] **O5. The owner's 3C509B-TPO on the 386 (2026-12-04): found, `Tx 8`,
  `Rx 0`, DHCP `No server`.** CLOSED: a faulty switch, not the driver or
  the cable; with the line live the card received and took the 4K rung.
  The readout below stays as the instrument for the next card. `make ETHDIAG=1` is the field instrument: on a
  3c509 the page's Router and Name rows read `M` media status (0800h = link
  beat), `S` receive status, `F` receive FIFO free, `C` the internal
  configuration's high word (the partition), `D` drops and `T` the last
  transmit status. `EL3NOSPLIT=1` leaves the EEPROM's partition alone, the
  A/B against O3. On 86Box's 3c509B: `MA8C0 S8000 F1800`, `C0001 D0000 T00`.
- **O4. The 3c503 on a real XT** with an 8-bit slot and a slow gate array:
  check `E2_SPIN` against the field run's counters.

## How it was built

1. Measured the two drivers' symbol spans to separate stack bytes from card
   bytes. That showed the card code was ~1KB against ~10KB of stack in each.
2. Tried "a shared library file" on paper. Every card would still need a
   driver, plus a loader, a second claim and a second ABI. Rejected for the
   slot, which needs neither.
3. NASM constraints shaped the slot: `vstart` must be a critical expression
   (so the slot is at the fixed offset 32), and `times` takes no forward
   reference across sections (so the store's padding is a section of its
   own).
4. The probe order is a safety order: nothing that WRITES to an unknown port
   runs before the reads-only probes have had their turn.
