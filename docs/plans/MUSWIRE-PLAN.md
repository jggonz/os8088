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

- [x] **S1 Proxy: list.** `GET /music/v1/list?src=search&q=space&p=1` on the
  site answers an `MWL1` of `.MOD` songs from The Mod Archive; `tophits`,
  `topscore`, `featured`, `new`, `random` and `genre` answer too.
  *Evidence:* node tests over recorded pages; a live `wrangler dev` request.
  *Done:* os8088-web `music-wire`, `npm test` 123/123; live through `wrangler dev` in `tests/muswire.py --live`.
- [x] **S2 Proxy: info and get.** `info?id=40475` answers Elysium's `MWI1`
  (Jester, 4 channels); `get?id=40475` answers its 130,010 bytes with a
  `Content-Length`; a 413/404/415 for the refusals.
  *Evidence:* node tests; a live request.
  *Done:* node tests for every MWI1 field and the 413/404/415 refusals; a live 291K module fetched and played. MWI1's size is an upper bound until the module is cached.
- [x] **S3 Desktop icon.** Turning ETHER.DRV on shows `Music` beside `Wire`;
  turning it off removes it; SYSTEM.CFG never carries it; a 360KB system disk
  shows no icon. *Evidence:* QEMU boot with and without the card, screenshots,
  a host read of SYSTEM.CFG after a save.
  *Done:* `muslink` soak row (one live `'N'` row, a stale one dropped at boot, none on the 360KB disk); `docs/muswire/desk/` link/unloaded/360 shots. Not driven by hand: a shortcut save after the link appears (covered by `sc_m_save`'s early return).
  *Withdrawn 2026-12-19* (`MUSWIRE-PLAYER-PLAN.md` P3): when Music Wire left the OS disks for The Wire, the link, `OSAPI_NET_MARK` and the `muslink` row were taken out; `CTRL.DRV` and `ETHER.DRV` are their pre-#505 bytes again. The shots in `docs/muswire/desk/` record what it looked like.
- [x] **S4 Window and search.** Double-clicking `Music` opens Music Wire; a
  search lists songs; selecting one fills the detail strip.
  *Evidence:* QEMU row against the fixture server; screenshots per adapter.
  *Done:* `muswire` soak row; `docs/muswire/shots/vga-4-search.png` and the EGA/CGA/Hercules search shots.
- [x] **S5 Browse.** The STORE and GENRES rows and Prev/Next fetch their
  lists. *Evidence:* the QEMU row's requests log.
  *Done:* the row's request log (`list?src=tophits&p=1`, info), `vga-1-list`/`vga-3-genre` from live data.
- [x] **S6 Download.** Download... writes the module byte-identical, past
  64KB, to the chosen disk with a progress bar. *Evidence:* host FAT read of
  the data disk after the row.
  *Done:* a 116,085-byte module byte-identical on B: by host FAT read; live 291K `vga-5-downloading.png`.
- [x] **S7 Play.** Play opens the module in Tracker. *Evidence:* a Tracker
  window titled with the module after Play; screenshot.
  *Done:* the row checks Tracker LOADED the module, not just opened; `vga-7-tracker.png`. Passes on kern_mega (86Box).
- [x] **S8 No network.** With no driver the window says what to do and greys
  the buttons. *Evidence:* screenshot, QEMU without a NIC.
  *Done:* the row's no-NIC boot (`mw_nodrv 1`, 0 requests); `vga-9-nonet.png`.
- [x] **S9 Faces.** VGA colour, EGA, CGA and Hercules faces drawn, every pixel
  inside the window, readable in 1bpp. *Evidence:* screenshots per adapter.
  *Done:* `--video ega/cga/herc` fixture and live; `compare-{vga,ega,cga,herc}.png`. MartyPC VGA XT: repaint 630 ms, selection 116 ms. Hercules is QEMU's renderer, not a card.
- [x] **S10 Ships.** On the 720KB, 1.2MB, 1.44MB, mega and live system disks
  in SYSTEM/, at network360's root; all four geometries verify.
  *Evidence:* `os88disk.py --verify`, t_image/t_diskverify.
  *Done:* t_image/t_diskverify/retired/livefull green in `make test-full` (77 passed, 2 fixed and rerun, 5 skipped for cc/pagedesk); guide line and manual; os8088-360 689/706, setup-360 705/706.

## 3. Waves

1. Contract, plan, mockups (this file, §147, docs/muswire/design/).
2. Proxy (os8088-web branch `music-wire`) — S1, S2.
3. Desktop link (a driver-side OSAPI_SEG alias, no kernel bytes; CTRL.DRV `'N'` rows, wirezone.inc) — S3.
4. Package (apps/muswire) — S4-S9.
5. Disks, suite row, screenshots, diary — S10, the PR.

## 4. Verification schedule

CLAUDE.md's: host builds and fast checks per wave; the `muswire` soak row,
`thewire`, `deskitem`, the image rows and `make test-full` once after the
last wave.
