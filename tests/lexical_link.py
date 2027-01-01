"""Lexical §154.1 over two real emulated UARTs, including lost and duplicate turns."""

from pathlib import Path
import sys
import tempfile
import time
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import parlor_play as P
import wirefleetlink as F
import wireball as W
import os88qemu as Q
import dispapps


class Peer(W.Machine):
    def __init__(self, directory, index):
        super().__init__(
            directory,
            index,
            app="lexical",
            filename="LEXICAL.O88",
            disk=W.artifact("parlor.img"),
            prefix="_",
        )
        self.mo = F.Mouse(self)
        self.ui = F.UI(self, mouse=self.mo, sym=W.S, verbose=False)

    def field(self, key, n=2):
        return self.value("_" + key, n)

    def raw(self, key, n):
        return bytes(self.readseg(self.seg, self.sy["_" + key], n))

    def state(self):
        return [
            self.field(k)
            for k in (
                "net_mode",
                "net_ready",
                "lx_port",
                "lx_seq",
                "lx_pending",
                "captain",
                "count",
                "committed",
                "score",
            )
        ]

    def wait(self, condition, what):
        assert Q.acted(self, condition, secs=28, what=what), (what, self.state())
        W.settle(self)

    def press(self, *keys):
        for name in keys:
            self.key(name)
            Q.pace(self, 0.15)
            W.settle(self)
            self.seg = dispapps.pkg_seg(self, 0)[1]

    def shot(self, name):
        path = self.directory / (name + ".ppm")
        self.hmp('screendump "' + str(path) + '"')
        with Image.open(path) as im:
            im.save(W.artifact(name + ".png"))


def main():
    started = time.monotonic()
    # W.Machine expects a single-name package directory. Use the same
    # byte-matched map as the single-guest test for our shared directory.
    sy = P.symbols("lexical")
    sy["os88_image_end"] = (P.BUILD / "lexical.bin").stat().st_size
    dispapps._MAPS[("lexical", ())] = sy
    with tempfile.TemporaryDirectory(prefix="lex-", dir="/tmp") as td:
        machines = []
        wire = None
        try:
            for index in range(2):
                machines.append(Peer(Path(td), index))
                print("opened", index, machines[-1].state(), flush=True)
            a, b = machines
            wire = W.Cable(machines)
            a.press("f5")
            b.press("f6")
            for m in machines:
                m.wait(lambda: m.field("net_ready") == 1, "paired")
                print("linked", m.state(), flush=True)
                assert m.field("lx_port") == m.linkport + 1
            assert a.raw("rack", 14) == b.raw("rack", 14)
            b.press("l")
            assert b.field("count") == 0, "joiner moved first"
            a.press("f7", *"pixel")
            assert a.field("count") == 5 and b.field("count") == 0
            wire.enabled = False
            start = len(wire.observed[0])
            a.press("ret")
            a.wait(lambda: len(wire.observed[0]) - start >= 30, "dropped turn")
            assert a.field("lx_pending") and not b.field("committed")
            replay = bytes(wire.observed[0][start:])
            wire.enabled = True
            b.wait(lambda: b.field("committed") == 5, "retry reached joiner")
            a.wait(lambda: not a.field("lx_pending"), "acknowledged")
            wire.inject(1, replay)
            x, y, _, _ = b.ui.window("Lexical").content
            b.mo.click(x + 300, y + 169)
            W.settle(b)
            b.press("tab", *"ogic", "ret")
            a.wait(lambda: a.field("committed") == 9, "return turn received")
            b.wait(lambda: not b.field("lx_pending"), "return turn acknowledged")
            print("two plays", a.state(), b.state(), flush=True)
            assert a.raw("score", 4) == b.raw("score", 4) == bytes([28, 0, 16, 0])
            assert a.raw("chart", 289) == b.raw("chart", 289)
            for m in machines:
                m.mo.to(7, 30)
                m.shot("lexical-link-" + str(m.index))
            a.press("f3")
            b.wait(lambda: b.field("lx_seq") == 3, "trade")
            assert a.raw("bag", a.field("left")) == b.raw("bag", b.field("left"))
            b.press("f4")
            a.wait(lambda: a.field("passes") == 1, "first pass")
            a.press("f4")
            b.wait(lambda: b.field("done") == 1, "second pass")
            assert a.field("done") and a.field("lx_seq") == b.field("lx_seq") == 5
            a.press("f9")
            assert a.field("net_mode") == 0
            for m in machines:
                m.ui.close(m.ui.window("Lexical"))
                m.wait(lambda: m.read(W.S("ser_row"), 2) == b"\xff\xff", "UART released")
                m.mo.to(92, 64)
                assert m.mo.where()[:2] == (92, 64)
        except Exception:
            for m in machines:
                print("failure", m.index, m.state(), flush=True)
                m.shot("lexical-link-error-" + str(m.index))
            raise
        finally:
            if wire:
                wire.close()
            for m in machines:
                m.cleanup()
    print("Lexical UART pair passed in", round(time.monotonic() - started, 1), "s")


if __name__ == "__main__":
    main()
