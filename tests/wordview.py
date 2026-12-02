"""Scroll Word back to an exact visible row for pixel-reference checks."""


def repaint_at(m, addr, click, target):
    """Draw the requested top from scratch through the live scrollbar."""
    def word(name):
        return int.from_bytes(m.read(addr(name), 2), "little")

    x = word("wd_sbr") - 5
    up, down = word("wd_ty") + 4, word("wd_sbb") - 4
    if word("wd_top") == target:
        click(x, down)
        if word("wd_top") == target:     # at the end of the document
            click(x, up)
    current = word("wd_top")
    if current == target:
        return False
    while current != target:
        # wd_scrollpaint and wd_sigsame both reject a stale screen signature.
        # The return gesture therefore takes Word's full paint path.
        m.write(addr("wd_sigok"), bytes([0]))
        click(x, up if current > target else down)
        previous, current = current, word("wd_top")
        if abs(current - target) >= abs(previous - target):
            return False
    return True
