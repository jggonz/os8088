# MUSWIRE-PLAN — Music Wire, the online music library

Contract: SPEC.md §147. Diary: docs/HOW-MUSWIRE-WAS-BUILT.md. Mockups and the
exact prompt: docs/muswire/design/.

The request (2026-12-18): a Music Wire app that leverages The Wire's code,
shows up on the desktop when a network is detected, and searches, browses and
downloads MOD music from modarchive.org through a proxy on the os8088.com
Cloudflare backend, with an iTunes-like look.

## 1. Facilities mapped before the contract

| need | existing facility | decision |
|---|---|---|
| HTTP/1.0 client, worker, wake byte, generation | `apps/thewire/wrhttp.inc` (§92.4-92.5) | `%include`d unchanged; Music Wire supplies its names |
| host and port | `WIRE.CFG` (§92.4), `wrsc.inc`'s parser | the same file; prefix fixed at `/music/v1/` |
| socket driver lookup | `apps/os88sock.inc` `net_find` | as The Wire |
| a desktop icon when a network driver is up | `drivers/wirezone.inc` + `OSAPI_DESK_ITEM` (§26.7, §26.9.6) | a driver-added **network link** (`'N'` row), §147.9 |
| a file of any size | `apps/os88wseq.inc` | the download's writer |
| play a module | Tracker (§45) and `OSAPI_PKG_START`'s document arm (§21.5.3) | Play hands the file to the `.MOD` association |
| the server | `../os8088-web/src/worker.js`, `src/wire.js`'s fixed-length stream | `src/music.js`, `/music/v1/*` |
| a styled face | `retro-face` skill, `apps/os88flat.inc`, WireChat's colour face | wide / mid / compact faces, 4bpp and 1bpp |

## 2. Stories

Each story names its user-visible outcome and the evidence that proves it.

- [ ] **S1 Proxy: list.** `GET /music/v1/list?src=search&q=space&p=1` on the
  site answers an `MWL1` of `.MOD` songs from The Mod Archive; `tophits`,
  `topscore`, `featured`, `new`, `random` and `genre` answer too.
  *Evidence:* node tests over recorded pages; a live `wrangler dev` request.
- [ ] **S2 Proxy: info and get.** `info?id=40475` answers Elysium's `MWI1`
  (Jester, 4 channels); `get?id=40475` answers its 130,010 bytes with a
  `Content-Length`; a 413/404/415 for the refusals.
  *Evidence:* node tests; a live request.
- [ ] **S3 Desktop icon.** Turning ETHER.DRV on shows `Music` beside `Wire`;
  turning it off removes it; SYSTEM.CFG never carries it; a 360KB system disk
  shows no icon. *Evidence:* QEMU boot with and without the card, screenshots,
  a host read of SYSTEM.CFG after a save.
- [ ] **S4 Window and search.** Double-clicking `Music` opens Music Wire; a
  search lists songs; selecting one fills the detail strip.
  *Evidence:* QEMU row against the fixture server; screenshots per adapter.
- [ ] **S5 Browse.** The STORE and GENRES rows and Prev/Next fetch their
  lists. *Evidence:* the QEMU row's requests log.
- [ ] **S6 Download.** Download... writes the module byte-identical, past
  64KB, to the chosen disk with a progress bar. *Evidence:* host FAT read of
  the data disk after the row.
- [ ] **S7 Play.** Play opens the module in Tracker. *Evidence:* a Tracker
  window titled with the module after Play; screenshot.
- [ ] **S8 No network.** With no driver the window says what to do and greys
  the buttons. *Evidence:* screenshot, QEMU without a NIC.
- [ ] **S9 Faces.** VGA colour, EGA, CGA and Hercules faces drawn, every pixel
  inside the window, readable in 1bpp. *Evidence:* screenshots per adapter.
- [ ] **S10 Ships.** On the 720KB, 1.2MB, 1.44MB, mega and live system disks
  in SYSTEM/, at network360's root; all four geometries verify.
  *Evidence:* `os88disk.py --verify`, t_image/t_diskverify.

## 3. Waves

1. Contract, plan, mockups (this file, §147, docs/muswire/design/).
2. Proxy (os8088-web branch `music-wire`) — S1, S2.
3. Desktop link (kernel route, CTRL.DRV `'N'` rows, wirezone.inc) — S3.
4. Package (apps/muswire) — S4-S9.
5. Disks, suite row, screenshots, diary — S10, the PR.

## 4. Verification schedule

CLAUDE.md's: host builds and fast checks per wave; the `muswire` soak row,
`thewire`, `deskitem`, the image rows and `make test-full` once after the
last wave.
