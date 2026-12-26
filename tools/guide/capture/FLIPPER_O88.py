"""Floppy Flipper's screenshots, for tools/guide/manuals/FLIPPER_O88.md.

    python3 tools/guide/capture/run.py FLIPPER_O88 --machine os8088_xt_vga_144 --apps build/flip-720.img

The 720KB disk has all three tables; an XT with 1.44MB drives reads it."""
import os88marty as M


def capture(ui, shot):
    m = ui.m
    glass = (0, 0, 640, 400)                # the game's 400 lines; what MartyPC has under them is the border's

    def play(n):
        """The window's n-th table, launched: attract is on the glass."""
        for _ in range(n):
            m.key("ArrowDown")
            M.guest_sleep(m, 3)
        m.key("Enter")
        M.guest_sleep(m, 30)

    ui.open_drive("B")
    ui.open("FLIPPER.O88")
    M.guest_sleep(m, 12)
    ui.mo.to(2, 24)
    shot("flipper-window", window="Floppy Flipper", pad=8)
    m.key("KeyO")
    shot("flipper-options", window="Floppy Flipper", pad=8)
    m.key("Escape")
    ui.settle()
    for i, name in enumerate(("event-horizon", "640k", "escapement")):
        play(1 if i else 0)
        m.key("KeyH")
        M.guest_sleep(m, 5)
        shot("flipper-%s-help" % name, rect=glass, settle=False)
        m.key("Escape")
        M.guest_sleep(m, 2)
        m.key("Enter")                      # a game: the plunger, or the ball at the keyboard
        M.guest_sleep(m, 8)

        m.key("Space")
        M.guest_sleep(m, 5 if i == 0 else 3)    # (the black hole in view; the bus; the clock)
        shot("flipper-%s-play" % name, rect=glass, settle=False)
        m.key("Escape")
        M.guest_sleep(m, 8)
        ui.settle()
