"""Install's screenshots, for tools/guide/manuals/INSTALL_O88.md.

Needs a machine with a hard disk:

    python3 tools/guide/capture/run.py INSTALL_O88 --machine os8088_xt_vga_hdd

The disk is MartyPC's bundled 31MB XT-IDE image (a DOS partition), copied
into the instance's own directory. The script walks the wizard to Step 3 and
cancels: nothing is installed and nothing is written.
"""
def capture(ui, shot):
    ui.path("A:/INSTALL.O88")
    shot("install-welcome")
    ui.press("Enter")                   # the hard disk
    ui.press("Enter")                   # where to put it
    shot("install-slot")
    ui.press("Enter")                   # keep or erase
    shot("install-mode")
    ui.press("Escape")                  # cancel without writing
