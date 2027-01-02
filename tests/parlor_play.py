"""Parlor game acceptance and XT keyboard redraw measurements (§155)."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import traceback

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import os88build

# os88geom selects the window stride when it is imported.
if __name__ == "__main__" and "--small" in sys.argv:
    os88build.use_build("build/smallk")
    os.environ["OS88_DEFINES"] = "KERN_SMALL"

import os88marty as M
import os88ui
import os88geom as G

BUILD = ROOT / os88build.at("build/os8088-360.img")
BUILD = BUILD.parent
MACHINES = dict(
    vga="os8088_xt_vga",
    cga="os8088_5150_cga_gla",
    herc="os8088_5150_herc_gla",
    ega="xt_ega_640k",
)


def symbols(game):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        mp = path / "symbols"
        binary = path / "game.bin"
        subprocess.run(
            [
                os.environ.get("NASM", "nasm"),
                "-f",
                "bin",
                "-w+error",
                "-I",
                "apps/",
                "-I",
                str(BUILD) + "/",
                "--before",
                f"[map all {mp}]",
                "-o",
                str(binary),
                f"apps/parlor/{game}.asm",
            ],
            cwd=ROOT,
            check=True,
        )
        assert binary.read_bytes() == (BUILD / (game + ".bin")).read_bytes(), game
        return {
            key: int(value, 16)
            for value, key in re.findall(
                r"^ *[0-9A-F]+ +([0-9A-F]+) +(\w+) *$", mp.read_text(), re.M
            )
        }


class Game:
    def __init__(self, ui, name, adapter, args):
        self.ui, self.m, self.name = ui, ui.m, name
        self.sym = symbols(name)
        self.adapter = adapter
        self.args = args
        self.frames = []
        self.win = ui.open(name.upper() + ".O88")
        ui.still()
        slot = self.m.read(self.m.sym("wm_owner") + self.win.i, 1)[0]
        self.owner = self.m.sym("inst_tab") + G.I_RECSZ * slot
        self.pkg = M.Pkg(self.m, self.win, sym=ui.sym)
        assert self.word("shift") == (adapter == "cga")
        assert self.word("mono") == (adapter in ("herc", "cga"))
        self.x, self.y, right, bottom = self.win.content
        self.scale = 2 if adapter == "cga" else 1
        w, h = (600, 304) if name != "mahjong" else (544, 256)
        assert (
            right - self.x + 1 >= w and bottom - self.y + 1 >= h // self.scale
        ), self.win.content
        self.ui.mo.to(16, 36)
        ui.still()

    def word(self, var):
        return self.pkg.word(self.sym["_" + var])

    def lines(self):
        if self.name == "lexical":
            return [
                self.word("score"),
                self.pkg.word(self.sym["_score"] + 2),
                self.word("captain"),
                self.pkg.read(self.sym["_recent"], 23).split(b"\0")[0].decode("ascii"),
            ]
        if self.name == "checkers":
            return [self.word(k) for k in ("turn", "jumps", "picked", "dest", "saved")]
        if self.name == "starhop":
            return [self.word(k) for k in ("mode", "turn", "player", "history",
                                           "waiting", "selected", "focus", "hops")]
        if self.name == "reefline":
            return [self.word(k) for k in ("local", "moves", "result", "column",
                                            "who", "falling")] + [
                self.pkg.word(self.sym["_wins"] + offset) for offset in (2, 4)]
        if self.name == "hangman":
            return [self.word(k) for k in ("phase", "round_no", "score", "misses",
                                            "remaining", "selection", "duel_mode")]
        raw = self.pkg.read(self.sym["_status"], 115)
        return [raw[i : i + 23].split(b"\0")[0].decode("ascii") for i in range(0, 115, 23)]

    def click(self, x, y):
        self.ui.mo.click(self.x + x, self.y + y // self.scale)
        self.ui.still()

    def image(self):
        if self.adapter in ("cga", "herc"):
            w, h, rows = self.m.vram(self.adapter)
            return Image.frombytes("L", (w, h), bytes(b * 255 for row in rows for b in row))
        w, h, rgb = self.m.fbuf()
        return Image.frombytes("RGB", (w, h), rgb)

    def shot(self, suffix=""):
        if not self.args.shots:
            return
        self.ui.mo.to(16, 36)
        self.ui.still()
        im = self.image()
        im.save(self.args.shots / (self.name + "-" + self.adapter + suffix + ".png"))

    def measure(self, key):
        # Count from the shipping C keyboard callback to its near return.
        if not self.args.bench:
            self.ui.press(key)
            return
        stamps = []

        def hit(m, record):
            stamps.append(record["cycles"])
            if len(stamps) == 1:
                reg = record["regs"]
                saved = m.read(reg["ss"] * 16 + reg["sp"], 2)
                m.bp_exec(reg["cs"] * 16 + int.from_bytes(saved, "little"))
            else:
                m.bp_exec()

        with M.bp_trace(
            self.m, self.pkg.seg * 16 + self.sym["_os88_onkey"], regs=True, on_hit=hit
        ) as trace:
            self.m.key(key)
            trace.until(lambda: len(stamps) >= 2, self.name + " keyboard return", limit=20)
        self.ui.still()
        clocks = stamps[1] - stamps[0]
        print(
            self.name,
            self.adapter,
            key,
            clocks,
            "cycles",
            round(1000 * clocks / M.GUEST_HZ, 2),
            "ms",
        )

    def check(self):
        print(self.name, self.adapter, self.lines(), flush=True)
        self.shot("-open")
        before = self.image()
        getattr(self, self.name)()
        self.ui.mo.to(16, 36)
        self.ui.still()
        print(self.name, self.adapter, self.lines(), flush=True)
        self.shot()
        after = self.image()
        region = self.x, self.y, self.x + 352, self.y + 256 // self.scale
        assert before.crop(region).tobytes() != after.crop(region).tobytes(), self.name
        if self.name == "hangman":
            self.hangman_controls()
        if self.name == "starhop":
            self.starhop_controls()
        if self.name == "checkers":
            self.ui.press("F3").still()
            self.click(96, 101)
            assert self.word("turn") == 2
            self.ui.press("KeyU")
            assert self.word("turn") == 1
            self.ui.keys("F2", "F4").still()
            assert self.word("saved") == 2 and self.word("jumps") == 1, self.lines()
            self.ui.keys("KeyH", "Enter")
            assert self.word("turn") == 2 and self.word("saved") == 3, self.lines()
            self.ui.press("KeyU")
            assert self.word("turn") == 1
            self.ui.keys("F1", "F1")
            assert not self.word("help_open")
        if self.name == "lexical":
            self.click(420, 196)
            self.click(36, 24)
            self.click(496, 224)
            assert self.word("count") == 1 and self.lines()[:3] == [28, 16, 0]
            self.click(544, 250)
            assert self.word("count") == 0
            self.ui.keys("F1", "F1")
            assert not self.word("instructions")
            if self.args.small:
                self.ui.press("F5")
                assert not self.word("net_mode"), "small kernel has no timer lease"
        self.ui.press("F2").still()
        self.ui.close(self.win)
        self.wait("instance released", lambda: self.m.read(self.owner + G.I_STATE, 1)[0] == 0)
        assert self.win.title not in self.ui.titles()

    def lexical(self):
        self.measure("KeyP")
        if self.args.bench:
            self.shot("-design")
        if self.args.bench:
            self.m.pause()
            self.m.key("KeyI")
            r = self.m.flicker(frames=45)
            self.m.run()
            self.ui.still()
            print("letter flicker", r["settled"], r["moved_frames"], r["worst_transient"])
            assert r["settled"]
        else:
            self.ui.press("KeyI")
        self.ui.keys("KeyX", "KeyE", "KeyL", "Enter")
        assert self.lines()[:3] == [28, 0, 1], self.lines()
        self.click(300, 169)
        self.ui.keys("Tab", "KeyO", "KeyG", "KeyI", "KeyC")
        self.click(496, 224)
        assert self.lines()[:3] == [28, 16, 0], self.lines()
        assert "LOGIC" in self.lines()[3]

    def marble_map(self):
        return self.pkg.read(self.sym["_board"], 21 * 32)

    def starhop(self):
        assert self.lines()[:5] == [5, 0, 1, 0, 0], self.lines()
        before = self.marble_map()
        self.measure("Tab")
        assert self.word("focus") and not self.word("selected")
        self.ui.press("Escape")
        self.click(552, 266)  # Hint
        src, dst = self.word("selected"), self.word("focus")
        assert src and dst and before[src] == 1 and before[dst] == 0
        assert self.pkg.read(self.sym["_legal"] + dst, 1) == b"\x02"
        self.shot("-hint")
        replay = self.args.showcase and self.args.shots and self.adapter == "vga"
        if replay:
            self.frames.append(self.image())
        self.click(510, 236)  # Jump
        self.wait("five replies", lambda: self.word("history") == 6 and not self.word("waiting"))
        assert self.lines()[:5] == [5, 0, 1, 6, 0], self.lines()
        after = self.marble_map()
        assert after[dst] == 1 and after[src] != 1
        for team in range(1, 7):
            assert after.count(team) == 10
            assert any(n == team and after[i] != n for i, n in enumerate(before))
        self.ui.press("F3").still()
        self.click(464, 266)  # Undo an entire six-move round.
        assert not self.word("history") and self.marble_map() == before
        self.ui.press("F4").still()
        assert self.word("history") == 6 and self.marble_map() == after
        self.ui.press("KeyH").still()
        assert self.word("selected") and self.word("focus"), self.lines()
        if self.args.showcase:
            # All turns from the normal opening, ending with a hop over aqua.
            self.ui.mo.to(16, 36)
            self.ui.still()
            for _ in range(10):
                assert self.word("selected") and self.word("focus"), self.lines()
                if replay:
                    self.frames.append(self.image())
                self.ui.press("Enter").still()
                if self.word("hops"):
                    self.ui.press("Enter").still()
                self.wait("full round", lambda: not self.word("turn") and not self.word("waiting"))
                self.ui.press("KeyH").still()
            src, dst = self.word("selected"), self.word("focus")
            assert self.marble_map()[(src + dst) // 2] == 6, self.lines()
            if replay:
                self.frames.append(self.image())
                self.frames[0].save(
                    self.args.shots / "starhop.gif",
                    save_all=True,
                    append_images=self.frames[1:],
                    duration=[650] * (len(self.frames) - 1) + [2000],
                    loop=0,
                )

    def starhop_controls(self):
        self.ui.keys("F1", "F1").still()
        assert not self.word("help_open")
        self.ui.keys("KeyM", "KeyM").still()
        assert self.lines()[:5] == [1, 0, 1, 0, 0], self.lines()
        self.click(194, 224)
        self.click(180, 208)
        assert self.word("player") == 2, self.lines()
        self.ui.keys("KeyM", "KeyM", "KeyM", "Tab", "Enter").still()
        assert self.word("mode") == 4 and self.word("selected") != 0
        self.click(450, 294)
        assert self.word("mode") == 5 and self.word("selected") == 0

    def checkers(self):
        self.measure("Tab")
        self.ui.press("KeyM")
        self.click(144, 203)
        self.click(192, 169)
        assert self.word("turn") == 2, self.lines()
        self.click(96, 101)
        self.click(144, 135)
        assert self.word("jumps") == 1
        self.click(192, 169)
        assert self.word("picked") != 0

    def wait(self, what, condition):
        M.until(self.m, lambda _: condition(), what, guest=12)
        self.ui.still()

    def hangman(self):
        self.ui.press("F5")
        assert self.word("phase") == 1
        self.ui.keys(*["Key" + ch for ch in "KEYBOARD"], "Enter")
        assert self.word("remaining") == 8 and self.word("duel_mode")
        if self.args.showcase:
            self.ui.keys("F2", "F4").still()
            assert self.lines() == [0, 3, 240, 0, 8, 24, 0], self.lines()
        self.measure("KeyK")
        self.click(112, 194)  # E, third key on the top row
        assert self.word("remaining") == 6
        self.ui.press("KeyE")
        assert self.word("guesses") == 2
        replay = self.args.shots and self.adapter == "vga"
        for ch in "BADINST":
            self.ui.press("Key" + ch).still()
            if replay:
                self.ui.mo.to(16, 36)
                self.frames.append(self.image())
        assert self.word("misses") == 4 and self.word("remaining") == 3, self.lines()
        assert self.pkg.read(self.sym["_errors"], 4) == b"INST"
        if replay:
            self.frames[0].save(
                self.args.shots / "hangman.gif", save_all=True,
                append_images=self.frames[1:], duration=[420] * 6 + [1600], loop=0)

    def hangman_controls(self):
        # Solve and the round result both hide the letter selector. The
        # instruction beneath the title must still change on submission.
        self.click(554, 266)
        self.ui.keys(*["Key" + c for c in "KEYBOARD"]).still()
        region = (self.x + 448, self.y + 176 // self.scale,
                  self.x + 576, self.y + 208 // self.scale)
        submit = self.image().crop(region).tobytes()
        self.ui.press("Enter").still()
        assert self.word("phase") == 2 and self.word("score") in (80, 320)
        assert self.image().crop(region).tobytes() != submit, "stale Solve prompt"
        self.ui.keys("F2", "F1", "F1").still()
        assert not self.word("help_open")
        self.click(454, 190)
        assert self.word("selection") == 23
        self.click(564, 190)
        self.click(464, 266)  # Hint
        assert self.word("hint_used") and self.word("selection") == 24
        self.click(554, 266)  # Solve
        assert self.word("solving")
        self.ui.keys("KeyQ", "Enter").still()
        assert self.word("misses") == 1 and not self.word("solving")
        expected = self.lines()
        self.ui.press("F3").still()
        self.ui.keys("F2", "F4").still()
        assert self.lines() == expected and self.word("hint_used"), self.lines()
        assert self.pkg.read(self.sym["_errors"], 1) == b"?"

    def reef_showcase(self):
        # A real 1-1 match against the CPU. Play to a landing guide in column 4.
        self.ui.press("KeyM")
        for sequence, winner in (("1362354", 1), ("11377", 2), ("1257345372", 0)):
            for i, digit in enumerate(sequence):
                self.ui.press("Digit" + digit)
                self.wait("player and computer drops", lambda:
                          self.word("moves") > i * 2 and not self.word("falling")
                          and (self.word("result") or self.word("who") == 1))
            assert self.word("result") == winner, self.lines()
            if winner:
                self.ui.press("Enter").still()
        assert self.lines() == [0, 20, 0, 3, 1, 0, 1, 1], self.lines()

    def reefline(self):
        self.ui.press("KeyM")
        for i, c in enumerate("12234334464"):
            key = "Digit" + str(c)
            if i == 0:
                self.measure(key)
            elif self.args.bench and i == 1:
                self.m.pause()
                self.m.key(key)
                pacing = self.m.pace(frames=55)
                self.m.run()
                print("drop frame changes", [n for n, c in enumerate(pacing["changed"]) if c])
            elif self.args.shots and self.adapter == "vga":
                self.m.pause()
                self.m.key(key)
                for _ in range(36):
                    # host: Sample the GIF every two video frames, including mid-drop.
                    self.m.advance(frames=2)
                    if self.word("moves") == i + 1:
                        break
                    picture = self.image()
                    if picture.tobytes() != self.frames[-1].tobytes():
                        self.frames.append(picture)
                self.m.run()
            else:
                self.ui.press(key)
            self.wait("piece lands", lambda: self.word("moves") == i + 1)
            if self.args.shots:
                self.frames.append(self.image())
        assert self.lines() == [1, 11, 1, 3, 1, 0, 1, 0], self.lines()
        self.ui.press("F3").still()
        self.click(464, 266)  # Undo includes the awarded point
        assert self.lines()[-2:] == [0, 0] and self.word("moves") == 10
        self.click(560, 266)  # Hint
        assert self.word("column") == 3
        self.click(518, 230)  # Drop
        self.wait("winning line", lambda: self.word("result") == 1)
        self.ui.press("Enter").still()
        assert not self.word("moves") and self.lines()[-2:] == [1, 0]
        self.click(456, 196)
        assert self.word("column") == 2
        self.ui.keys("F2", "F4").still()
        assert self.lines() == [1, 11, 1, 3, 1, 0, 1, 0], self.lines()
        self.ui.keys("F1", "F1").still()
        assert not self.word("help_open")
        if self.args.showcase:
            self.reef_showcase()
        if self.args.shots and self.adapter == "vga":
            self.frames[0].save(
                self.args.shots / "reefline.gif",
                save_all=True,
                append_images=self.frames[1:],
                duration=[95] * (len(self.frames) - 1) + [1500],
                loop=0,
            )

    def mahjong(self):
        self.measure("KeyH")
        for p in (self.word("hint1"), self.word("hint2")):
            assert p < 112
            self.click(20 + 24 * (p % 14), 16 + 32 * (p // 14))
        assert self.word("taken") == 1, self.lines()
        self.ui.press("KeyU")
        assert self.word("taken") == 0
        self.click(448, 240)
        assert self.word("hint1") < 112


def showcase_disk(directory):
    # Start from a valid §155.5 save to reproduce the supplied word and score
    # without altering the shipped word bag, RNG or running guest.
    record = bytearray(512)
    record[:12] = b"HM" + bytes((1, 3, 24, 24, 0, 24, 0, 0, 237, 0))
    record[44:281] = bytes(i for i in range(240) if i not in (0, 1, 24))
    total = 1
    for value in record[:510]:
        total = (total * 31 + value) & 65535
    record[510:] = total.to_bytes(2, "little")
    save = directory / "HANGMAN.SAV"
    save.write_bytes(record)
    disk = directory / "showcase.img"
    games = ("lexical", "checkers", "starhop", "reefline", "hangman", "mahjong")
    subprocess.run([sys.executable, "tools/os88disk.py", "-o", str(disk), "--size", "360",
                    *(str(BUILD / (g + ".o88")) for g in games),
                    "apps/parlor/README.TXT", "SYSTEM/APPDATA:" + str(save)],
                   check=True, stdout=subprocess.DEVNULL)
    return disk


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", choices=MACHINES, default="vga")
    parser.add_argument("--shots", type=Path)
    parser.add_argument("--showcase", action="store_true",
                        help="play longer matches and resume the Hangman reference round")
    parser.add_argument(
        "--bench", action="store_true", help="MartyPC callback cycles and frame sampling"
    )
    parser.add_argument(
        "--small", action="store_true", help="use small360.img and a 128 KB CGA machine"
    )
    parser.add_argument(
        "games",
        nargs="*",
        default=["lexical", "starhop", "mahjong", "reefline", "checkers", "hangman"],
    )
    args = parser.parse_args()
    if args.small:
        args.adapter = "cga"
    if args.bench and args.adapter == "ega":
        parser.error("--bench requires MartyPC")
    if args.shots:
        args.shots.mkdir(exist_ok=True, parents=True)
    start = time.monotonic()
    machine = "os8088_5150_cga_128k" if args.small else MACHINES[args.adapter]
    system = "small360.img" if args.small else "os8088-360.img"
    with tempfile.TemporaryDirectory() as tmp, os88ui.boot(
        str(BUILD / system),
        apps=str(showcase_disk(Path(tmp)) if args.showcase and "hangman" in args.games
                 else BUILD / "parlor360.img"),
        machine=machine, quick=True,
    ) as ui:
        ui.still(0)
        ui.open_drive("B")
        failed = []
        for name in args.games:
            game = Game(ui, name, args.adapter, args)
            try:
                game.check()
            except Exception:
                traceback.print_exc()
                failed.append(name)
                if game.win.title in ui.titles():
                    game.shot("-failure")
                    ui.close(game.win)
        assert not failed, failed
    print("Parlor", args.adapter, "passed in", round(time.monotonic() - start, 1), "s")


if __name__ == "__main__":
    main()
