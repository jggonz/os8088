#!/usr/bin/env python3
"""zipfree - SPEC.md 18.4.10.1: a FAT16 volume's free count is KEPT, so a
write does not read the whole FAT again to re-measure the Disk window's
status line (SPEC.md 22.7).

    make zipimg && python3 tests/zipfree.py

The user's case, on the machine it was seen on: os8088_xt_vga_zip0 (a 5160,
VGA, two 360KB drives, the Zip 100 VPI0 nibble drive on LPT1) booted off
os8088-360.img, the IBM-formatted zip100.img in the drive (FAT16, 49,039
clusters, a 192-sector FAT). Edit > Copy of a 44,516-byte SKIES.O88 off a B:
floppy, Edit > Paste into the Zip's Disk window. Before the count was kept,
the bar finished and nothing moved for ~4.3 guest seconds while the re-list
read all 192 FAT sectors again (207 sectors, 23 SCSI commands) to learn how
many clusters the paste had just taken.

  1  opening D: counts once: [dsk_fcvol] names a volume and [dsk_fcnt] is the
     host's own count of free clusters in the image (tools/os88zip.py)
  2  the paste: from the re-list's fm_measure on, the Zip reads NOTHING, the
     listing is on screen within a second of fcp_stop, it shows SKIES.O88,
     and the kept count is the host's again - dskw_setfat moved it by the
     clusters the file took (and B:, FAT12, never displaced it)
  3  Delete of SKIES.O88 in D:: the file is gone and the count is the host's
     again - the chain freed moved it back up
  4  the disk swapped BY HAND for zip100b.img (the drive's 06h, an I/O error
     that zaps the BPB bank): D: lists the other disk's files and the count
     is THAT disk's, 100 clusters more than the first one's - not the first
     disk's number carried across

Break on purpose: drop dskw_setfat's adjustment and step 2's count is 22
clusters high; drop dsk_bpb_bank_zap's forget and step 4 keeps the first
disk's count.
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tests")]
os.chdir(ROOT)
import os88marty as M                                      # noqa: E402
import os88ui                                              # noqa: E402
import os88zip                                             # noqa: E402
import zipdrive                                            # noqa: E402
import zipq                                                # noqa: E402

BOOT = "build/os8088-360.img"
MACHINE = "os8088_xt_vga_zip0"
SKIES = 44516

bad = []


def ok(cond, what, got=None):
    print("  [%s] %s%s" % ("PASS" if cond else "FAIL", what,
                           "" if got is None else "  (%r)" % (got,)))
    if not cond:
        bad.append(what)
    return cond


def host_free(m, img):
    """Free clusters in the host image, read with the guest stopped."""
    with zipq.paused(m):
        v, _ = os88zip.open_image(img)
        n = v.free_clusters()
        v.img.close()
    return n


def kept(m):
    """(volume, count) the kernel is keeping; volume None = none ([dsk_fcvol]
    is the volume PLUS ONE, so .bss's zero is "none")."""
    v = m.read(m.sym("dsk_fcvol"), 1)[0]
    return (v - 1 if v else None), \
        int.from_bytes(bytes(m.read(m.sym("dsk_fcnt"), 2)), "little")


def run():
    tmp = tempfile.mkdtemp(prefix="zipfree-")
    img = zipq.scratch_copy("zip100.img", tmp)
    other = zipq.scratch_copy("zip100b.img", tmp)
    bimg = os.path.join(tmp, "b.img")
    zipdrive.mkfloppy(bimg, {"SKIES.O88": os88zip.pattern(SKIES, 0x5C1E5)})

    with os88ui.boot(BOOT, apps=bimg, machine=MACHINE, zip=img, verbose=False) as ui:
        m = ui.m
        _row, seg, err, new = zipq.tick_zip(ui)
        if not ok(seg and not err and len(new) == 1,
                  "ZIP.DRV loaded and made one zone (seg %#06x, error %d)" % (seg, err), new):
            return
        L = new[0]

        # ---- 1: the first count is kept ----------------------------------
        wd = ui.open_drive(L)
        vol, cnt = kept(m)
        want = host_free(m, img)
        ok(vol is not None, "1: opening %s: keeps a count (volume %r)" % (L, vol))
        ok(cnt == want, "1: ...and it is the host's free clusters", (cnt, want))

        # ---- 2: the paste re-lists without re-counting ---------------------
        w = ui.open_drive("B")
        zipdrive.select(ui, w, "SKIES.O88")
        ui.menu_pick("Edit", "Copy")
        ui.open_drive(L)

        def hit(mm, _rec):
            return mm.zip_stats()["sectors_read"]
        with M.bp_trace(m, "fcp_stop", "fm_measure", on_hit=hit) as tr:
            ui.menu_pick("Edit", "Paste")
            M.until(m, lambda _: m.read(m.sym("fcp_busy"), 1)[0] == 0,
                    "the paste", guest=600.0)
            M.ui_done(m, "the paste's last repaint")
            c_end = int(m.status()["cycles"])
        rd_end = m.zip_stats()["sectors_read"]
        stop = tr.first("fcp_stop")
        meas = tr.last("fm_measure")
        if not ok(stop is not None and meas is not None and meas["cycles"] > stop["cycles"],
                  "2: the paste stopped and the window was re-measured after it"):
            return
        gap = (c_end - stop["cycles"]) / M.GUEST_HZ
        after = rd_end - meas["hit"]
        print("  fcp_stop -> listing drawn: %.2f guest s; Zip sectors read from "
              "fm_measure on: %d" % (gap, after))
        ok(after == 0, "2: the re-list's free count reads no FAT sector", after)
        ok(gap < 1.0, "2: the listing is up within a second of the bar ending", round(gap, 2))
        ok("SKIES.O88" in [n.upper() for n, _t in ui.listing(wd)],
           "2: ...and it lists SKIES.O88")
        vol2, cnt = kept(m)
        want2 = host_free(m, img)
        ok(vol2 == vol and cnt == want2,
           "2: the kept count followed the write (%d clusters taken)" % (want - want2),
           (vol2, cnt, want2))
        ok(want2 < want, "2: ...and the write did take clusters", (want, want2))

        # ---- 3: a delete gives them back ------------------------------------
        ui.raise_window(wd)
        zipdrive.select(ui, wd, "SKIES.O88")
        M.key_taken(m, "Delete")
        ui.still()
        M.key_taken(m, "Delete")                       # "Delete SKIES.O88? Del=yes"
        M.until(m, lambda _: "SKIES.O88" not in [n.upper() for n, _t in ui.listing(wd)],
                "SKIES.O88 to leave D:'s listing", guest=60.0)
        M.ui_done(m, "the delete's repaint")
        vol3, cnt = kept(m)
        want3 = host_free(m, img)
        ok(vol3 == vol and cnt == want3 == want,
           "3: Delete freed the chain and the kept count went back up",
           (vol3, cnt, want3, want))

        # ---- 4: a disk swapped by hand is counted afresh ---------------------
        ui.close(wd)
        m.zip_eject()
        M.guest_sleep(m, 0.5)
        m.zip_insert(other)
        wd = ui.open_drive(L)
        ok(zipdrive.listing_of(ui, wd) == zipq.listing_ref(other),
           "4: D: lists the OTHER disk's files", zipdrive.listing_of(ui, wd))
        vol4, cnt = kept(m)
        want4 = host_free(m, other)
        ok(want4 != want, "4: (the two disks' free counts differ)", (want, want4))
        ok(vol4 is not None and cnt == want4,
           "4: ...and the kept count is THAT disk's, not the first one's",
           (vol4, cnt, want4, want))

        s = m.zip_stats()
        ok(s["violations"] == 0, "the host did nothing the drive has no answer for",
           s["violations"])


def main():
    for need in ("zip100.img", "zip100b.img"):
        if not os.path.exists(zipq.qa_image(need)):
            sys.exit("zipfree: %s is missing - `make zipimg`" % zipq.qa_image(need))
    run()
    if bad:
        sys.exit("zipfree FAILED: %d check(s): %s" % (len(bad), "; ".join(bad[:4])))
    print("zipfree: all checks passed")


if __name__ == "__main__":
    main()
