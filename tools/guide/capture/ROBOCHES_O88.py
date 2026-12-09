"""RobotChess's screenshots, for tools/guide/manuals/ROBOCHES_O88.md.

    python3 tools/guide/capture/run.py ROBOCHES_O88 --apps build/games2-360.img

Plays 1. e4 d5 2. exd5 in 2-Player mode with docs/roboches/qa/rcqa.py's
driver, which waits on the game's own state through build/roboches.map.
The capture's Battle Stage takes about two minutes of guest time on an XT.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "docs", "roboches", "qa"))
import rcqa  # noqa: E402


class _RC(rcqa.RC):
    """rcqa's driver with the guide's shot in place of its own."""

    def __init__(self, ui, win, shot):
        super().__init__(ui, win, None, "guide")
        self._shot = shot

    def shot(self, name):
        if name.startswith("battle_"):
            self._shot("robochess-battle", window="RobotChess", settle=False)


def capture(ui, shot):
    win = ui.path("B:/ROBOCHES.O88")
    ui.still()
    rc = _RC(ui, win, shot)
    ui.menu_pick("Game", "2 Players")
    ui.still()
    rc.move("e2", "e4")
    rc.move("d7", "d5")
    rc.move("e4", "d5", shots_in_battle=(9,))
    ui.m.run()
    ui.still()
    shot("robochess-board", window="RobotChess")
    rc.key("KeyI")
    rc.settled("rc_invert", 1)
    shot("robochess-inverted", window="RobotChess")
    rc.key("KeyI")
    rc.settled("rc_invert", 0)
