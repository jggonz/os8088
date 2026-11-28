#!/usr/bin/env python3
"""Confirmed shutdown, cancellation, and the live terminal splash (§12.3.2).

    make && python3 tests/shutdown.py
    make small && python3 tests/shutdown.py --small

The kernel tick must STOP while the BIOS clock and spinner keep advancing.
A screenshot alone cannot distinguish a shutdown from a frozen desktop.
Ctrl-Alt-Del must still reach the ROM and warm-reset back into the kernel.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
SMALL = "--small" in sys.argv
if SMALL:
    os.environ["OS88_DEFINES"] = "KERN_SMALL"
    os.environ["OS88_BUILD"] = os.path.join(ROOT, "build", "smallk")
import os88marty as M
import os88sym as S
import os88ui

MEGA = bool(os.environ.get("OS88_MEGA"))


def word(m, name):
    return int.from_bytes(m.read(S.linear(name), 2), "little")


def run(card, machine, image):
    offsets, eq = S.syms(), S.equates()
    slot = S.linear("CPFP") + eq["CPE_SHUTDOWN"] * 4
    with os88ui.boot(image, apps="build/apps360.img", machine=machine,
                     quick=True) as ui:
        m = ui.m

        def seg():
            return int.from_bytes(m.read(slot + 2, 2), "little")

        def active():
            # The SLOT must name the loaded image: mod_need sets the row's
            # segment before it fills CPFP, and in between seg() is still
            # mod_gone's KERNEL_SEG - whose byte at sd_active's offset may
            # read 1 by layout, which handed the steps below garbage for the
            # dialog's origin (kernel size pass 16)
            mseg = word(m, "mod_tab")
            return (mseg != 0 and seg() == mseg and
                    m.readseg(seg(), offsets["sd_active"], 1) == b"\x01")

        def live():
            # CTRL.DRV is LIVE while its slots name its row's segment. A row
            # that still holds one with the slots on mod_gone is a dropped
            # image KEPT for the next open (SPEC.md 2.8.3, kern_big), which
            # is the release this row asks about, not a retention
            mseg = word(m, "mod_tab")
            return mseg != 0 and seg() == mseg

        def seg_kept(where, at):
            # the row still names the patched image (kept, not freed): its
            # bytes are what the next mod_need re-adopts
            mseg = word(m, "mod_tab")
            if not mseg:
                return False
            base = (m.lin(mseg, 0) if getattr(m, "bochs", False)
                    else mseg * 16)     # (kern_mega keeps its pool pair)
            return where == base + at

        def prompt():
            ui.menu_pick(0, "Shut Down...")
            M.until(m, lambda _: active(), "shutdown confirmation", limit=60)

        def cancelled(retained=False):
            # The prompt closes before a confirmed shutdown flushes settings.
            # Wait for the returning thunk to finish releasing its module too.
            M.until(m, lambda _: not active() and live() == retained,
                    "shutdown cancellation and module lifetime", limit=30)
            before = word(m, "ticks")
            M.guest_sleep(m, .5)
            assert word(m, "ticks") != before, "Cancel stopped the scheduler"
            assert live() == retained, "Incorrect CTRL.DRV lifetime"

        prompt()
        w, h, rgb = m.fbuf()
        M.write_png_rgb("build/shutdown-%s-confirm.png" % card, w, h, rgb)
        m.key("Escape")
        cancelled()

        prompt()
        left = int.from_bytes(m.readseg(seg(), offsets["sd_left"], 2), "little")
        top = int.from_bytes(m.readseg(seg(), offsets["sd_top"], 2), "little")
        ui.mo.click(left + 224, top + 72)
        cancelled()

        prompt()
        # Press on Shut Down and slide out: release must leave the modal up.
        ui.mo.drag(left + 96, top + 72, left + 16, top + 48)
        assert active(), "Sliding out confirmed shutdown"
        m.key("Escape")
        cancelled()

        # An existing panel keeps its module and its pending settings on Cancel.
        ui.menu_pick(0, "Control Panel")
        panel = ui.wait_window("Control Panel")
        m.write(S.linear("cp_wdirty"), b"\x01")
        prompt()
        m.key("Escape")
        cancelled(retained=True)
        assert m.read(S.linear("cp_wdirty"), 1) == b"\x01"
        ui.close(panel)
        M.until(m, lambda _: not live(), "panel module release", limit=30)

        if not SMALL:
            # Only the big kernel persists SYSTEM.CFG (SPEC.md 51.5.3). The
            # small writer is a one-byte RET beside the UI tail, not a file writer.
            # Inject a write-protected settings writer inside this private guest.
            # Shutdown must return to the live desktop with the dirty flag intact.
            m.write(S.linear("cp_wdirty"), b"\x01")
            prompt()
            # It patches the WRITER'S BODY, cpc_save, and not cp_cfg_save:
            # that is a three-byte `jmp` at the very end of the settings
            # core, so five bytes there wrote two over the first of the next
            # image section's (docs/plans/completed/ksp12/ctrl.md). cpc_save opens on six
            # one-byte pushes with no label among them, and the assert says so.
            #
            # UNDER BOCHS (kern_mega, tests/megaport.txt) THE FAILURE IS
            # INJECTED THROUGH DATA, NOT CODE. Bochs caches decoded
            # instructions per physical page and a debugger write does not
            # invalidate them (docs/BOCHS.md), and cpc_save has RUN by now:
            # closing the panel above flushed the dirty settings through it.
            # Since kern_mega KEEPS a dropped image and re-adopts it in place
            # (SPEC.md 2.8.3.3) this prompt runs the very bytes Bochs already
            # decoded. Measured: the five patched bytes read back in place,
            # yet [cp_wdirty] went to 0 and the machine sat on the terminal
            # splash - the ORIGINAL writer ran, the save succeeded and Shut
            # Down went through, which read as a module never released. So
            # there the system disk's NAME is what breaks: cpc_save's own
            # dskw_stat of KERNEL.SYS finds nothing and the writer answers
            # FERR_NOENT, a refusal the same path carries - cp_wdirty kept,
            # cp_dsave set, the desktop back.
            if getattr(m, "bochs", False):
                at = offsets["cpc_sysname"]
                assert m.readseg(seg(), at, 10) == b"KERNEL.SYS", \
                    "cpc_sysname is not where the map says"
                patch = b"KERNEL.SYQ"
            else:
                error = eq["FERR_WPROT"]
                patch = bytes((0xB8, error & 255, error >> 8, 0xF9, 0xC3))
                at = offsets["cpc_save"]
                inside = [v for k, v in offsets.items()
                          if k.startswith("cpc_save.") and v >= at]
                assert not inside or min(inside) >= at + len(patch), \
                    "the injected writer would overwrite a label inside cpc_save"
            where = (m.lin(seg(), at) if getattr(m, "bochs", False)
                     else seg() * 16 + at)          # (a selector: kern_mega)
            original = m.read(where, len(patch))
            m.write(where, patch)
            m.key("Enter")
            cancelled()
            assert m.read(S.linear("cp_wdirty"), 1) == b"\x01", "Failed save was forgotten"
            assert m.read(S.linear("cp_dsave"), 1) != b"\x00", "Failed save was not reported"
            # ...AND THE IMAGE PUT BACK: the drop KEEPS it (SPEC.md 2.8.3,
            # kern_mega's pool pair 2.8.3.3), so the next Shut Down re-adopts THESE bytes rather than
            # reading the file - the patched writer would fail the real flush
            # below. The claim is kept where it was (nothing claimed since)
            if seg_kept(where, at):
                m.write(where, original)

        # Pending settings must be written before stopping the OS.
        m.write(S.linear("cp_wdirty"), b"\x01")
        prompt()
        if card == "vga":
            m.key("Enter")
        else:
            ui.mo.click(left + 96, top + 72)
        old08 = m.read(S.linear("sch_old08"), 4)
        if MEGA:
            # kern_mega in protected mode takes IRQ0 through IDT gate 20h, so
            # the handover is the GATE naming sch_old08 (mega_t08, the ROM's
            # half) - and IVT 08h holding the BIOS's own tick, for a
            # reflection, rather than a selector:offset (KERN-MEGA-PLAN 14.157)
            rom08 = m.read(S.linear("mega_old08"), 4)
            gate = m.lin(eq["MEGA_SEL_IDT"], eq["MEGA_PIC_BASE"] * 8)
            M.until(m, lambda _: m.read(gate, 4) == old08 and
                    m.read(0x20, 4) == rom08, "BIOS timer handover", limit=60)
        else:
            M.until(m, lambda _: m.read(0x20, 4) == old08,
                    "BIOS timer handover", limit=60)
        M.guest_sleep(m, 1)
        frozen = word(m, "ticks")
        assert m.read(S.linear("cp_wdirty"), 1) == b"\x00", "Settings not flushed"
        assert m.inb(0x21) == 0xFC, "IRQs beyond the timer and keyboard enabled"
        assert m.inb(0x3F2) & 0xF0 == 0, "Floppy motor remains on"
        bios = int.from_bytes(m.read(0x46C, 2), "little")
        io = m.disk()
        angles, pictures = set(), set()
        # ONE SAMPLE A TICK, not one every quarter second: the spinner's 16
        # steps give 9 distinct cosines, and a fixed interval ALIASES onto a
        # few of them - on Bochs, whose guest_sleep ends on a clock read that
        # may lag, the samples fell ~9 ticks apart and read 5 values in one
        # run of 4 (mega-shutdown, the soak). Each sample waits for the BIOS
        # tick to MOVE, so consecutive samples are consecutive ticks
        #
        # ...AND A STEP IS ADVANCED, NOT POLLED FOR. Waiting for 40:6C to
        # move by a host-paced poll let the guest run past each look by
        # however late the host was, and the samples aliased again
        # (shutdown, the whole-tier soak, 2026-11-28) - while one tick apart
        # the spinner, which steps once every 2^SPL_SPINSH ticks
        # (kernel/splash.inc), shows only 5 steps in 20 samples and the bar
        # could never be met. So each sample is ONE SPINNER STEP of guest
        # time - 2^SPL_SPINSH BIOS ticks of 65536 PIT counts, 4 CPU cycles
        # each - and `advance` stops the guest on its own clock: 20 samples
        # are 20 consecutive steps, every one of the 16 positions and all 9
        # cosines, on any host, read with the guest stopped
        shift = int(re.search(r"^SPL_SPINSH\s+equ\s+(\d+)",
                              open(os.path.join(ROOT, "kernel", "splash.inc"))
                              .read(), re.M).group(1))
        # The step is measured on the GUEST'S BIOS clock, a quarter tick of
        # cycles at a time with the guest stopped at each look: cycles per
        # tick are an 8088's 262,144 on MartyPC and not on Bochs's 386, so a
        # fixed cycle count per step was right on one emulator only
        tick = lambda: int.from_bytes(m.read(0x46C, 2), "little")  # noqa: E731
        last = tick()
        for _ in range(20):
            for _q in range(64 << shift):
                m.advance(cycles=65536)
                if (tick() - last) & 0xFFFF >= 1 << shift:
                    break
            else:
                raise AssertionError("the BIOS tick did not move %d in %d "
                                     "quarter ticks" % (1 << shift, 64 << shift))
            last = tick()
            angles.add(m.readseg(seg(), offsets["sd_cos"], 2))
            if card != "vga":
                pictures.add(bytes(b for row in m.vram(card)[2] for b in row))
        m.run()
        assert len(angles) >= 6, "Shutdown spinner froze"
        if card != "vga":
            assert len(pictures) >= 6, "Spinner state moved but pixels froze"
        assert word(m, "ticks") == frozen, "OS tasks still run after shutdown"
        after = m.disk()
        for key in ("reads", "writes", "read_sectors", "write_sectors"):
            assert after.get(key) == io.get(key), "Disk I/O continued after shutdown"
        assert int.from_bytes(m.read(0x46C, 2), "little") != bios, "BIOS clock froze"
        # Ordinary keys cannot restart or leave the terminal screen, and are
        # drained so the ROM's buffer never fills and beeps.
        m.key("Enter")
        m.key("Escape")
        M.guest_sleep(m, .5)
        assert word(m, "ticks") == frozen, "Keyboard restarted the OS"
        assert m.read(0x41A, 2) == m.read(0x41C, 2), "Keys left in the BIOS buffer"
        w, h, rgb = m.fbuf()
        M.write_png_rgb("build/shutdown-%s-terminal.png" % card, w, h, rgb)
        midx, midy = word(m, "vid_cw") // 2, word(m, "vid_ch") // 2
        if card == "vga":
            pixels = [[any(rgb[(y*w+x)*3:(y*w+x+1)*3]) for x in range(w)]
                      for y in range(h)]
        else:
            # Mono VRAM avoids the rendered Hercules aperture's extra rows.
            w, h, pixels = m.vram(card)
        for y, row in enumerate(pixels):
            for x, lit in enumerate(row):
                logo = midx - 60 <= x < midx + 60 and midy - 42 <= y < midy - 1
                text = midx - 140 <= x < midx + 140 and midy + 16 <= y < midy + 24
                assert not lit or logo or text, \
                    "Stale desktop/cursor pixels at %d,%d" % (x, y)

        # Ctrl-Alt-Del reaches the ROM's own int 09h and warm-resets: the
        # machine boots again and the kernel's scheduler takes IRQ0 back.
        isr = S.linear("sch_isr")

        def reborn(_):
            if MEGA:
                # back in protected mode, with gate 20h the scheduler's again
                try:
                    v = m.read(m.lin(eq["MEGA_SEL_IDT"],
                                     eq["MEGA_PIC_BASE"] * 8), 4)
                except Exception:       # mid-reset: no GDT to resolve it by
                    return False
                return (int.from_bytes(v[:2], "little") == offsets["sch_isr"]
                        and word(m, "ticks") != frozen)
            v = m.read(0x20, 4)
            at = int.from_bytes(v[2:], "little") * 16 + int.from_bytes(v[:2], "little")
            return at == isr and word(m, "ticks") != frozen
        m.key("ControlLeft", down=True, up=False)
        m.key("AltLeft", down=True, up=False)
        try:
            m.key("Delete")
        finally:
            m.key("AltLeft", down=False, up=True)
            m.key("ControlLeft", down=False, up=True)
        M.until(m, reborn, "Ctrl-Alt-Del warm reset back into the kernel",
                limit=180)
        print("shutdown: %s cancellation, settings flush, halted tasks, live "
              "spinner and Ctrl-Alt-Del restart OK" % card)


def main():
    if SMALL:
        run("cga", "os8088_5150_cga_128k", "build/small360.img")
    else:
        # --card names ONE leg (kern_mega's Bochs has a VGA and nothing else)
        only = sys.argv[sys.argv.index("--card") + 1] \
            if "--card" in sys.argv else None
        for card, machine in (("vga", "os8088_xt_vga"),
                              ("cga", "os8088_5150_cga_gla"),
                              ("herc", "os8088_5150_herc_gla")):
            if only in (None, card):
                run(card, machine, "build/os8088-360.img")


if __name__ == "__main__":
    main()
