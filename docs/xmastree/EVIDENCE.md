# Christmas Tree Decorator: evidence

What was actually built, booted, measured and seen, per story of
[the plan](../plans/XMASTREE-PLAN.md). A row here names the instrument and
the build it ran on. Nothing is listed before it happened.

## Gate A

| what | instrument | result |
|---|---|---|
| baseline `make` at main `3e8378e86` | host | green |
| skeleton package builds and passes the fast tier | host, `make` | 59 passed, 0 failed, 1 skipped |
| skeleton window, Help > About, fullscreen and back, Quit | QEMU VGA, one look | seen; screenshots kept outside the repository until the acceptance pass |
