# Prism delivery plan

[Contract](../../SPEC.md#152-prism--a-gallery-of-moving-geometry-and-ray-tracing-appsprism-prismo88) · [Build diary](../HOW-PRISM-WAS-BUILT.md)

- [x] **Foundation** — define the drawing calls and limits so collections can be built independently in isolated worktrees.
- [x] **Solids** — explore six rotating 3D objects. Check distinct projections over time and visible edges or faces in mono.
- [x] **Rays** — watch six ray-traced pictures develop. Check highlights, occlusion, completion, cancellation and restart.
- [x] **Curves** — explore six animated mathematical constructions. Check distinct motion and bounds.
- [x] **Effects** — watch six moving scenes driven by particles, depth or colour. Check coverage and motion on the XT.
- [x] **Fractals** — develop six different patterns in strips. Check repeatability and detail across the CPU tiers.
- [x] **Viewer** — launch a native package, choose by mouse or keyboard, pause, step and restart. Restore a covered picture and close cleanly.
- [x] **Acceptance** — build all four floppy sizes. Inspect VGA, CGA, Hercules and EGA where available. Measure XT work and check faster machines, the regression rows and budgets. Record pictures, motion and limits in the PR.

All 30 studies have been seen in the integrated viewer on XT VGA.
See the [contact sheet](../prism/gallery.png).

## Findings from the shared QA pass

| Case | Observation and resolution | Evidence |
| --- | --- | --- |
| Torus Knot at the closing vertex | The last point missed the first in the reference projection. Wrap the angle at 256. All 512 colour and mono poses now join. | [XT VGA, top right](../prism/gallery.png) and the closure check in `prismhost` |
| Cover or hide the viewer during a paused frame | The worker could spend a step without displaying it. Retry the initial picture and charge a step only on a successful update. Resume the tour with a fresh interval. | 49 injected interruption and timing cases across colour, mono and CPU tiers passed after the fix. These inspect memory before any visible write. |
| Step from a completed still | The Step button did nothing. It now restarts the picture paused after its first strip. | `prism` checks CGA rows and the empty remainder of the page. [Completed still](../prism/128k.png) |

## Acceptance record

- All four data disks contained the same 10,247-byte package and README. The complete and live inventories include Prism.
- MartyPC covered the 4.77 MHz target, QEMU covered VGA and CGA-compatible mode, and 86Box covered XT EGA, 286 including protected mode, 386SX and 486DX2. [Pictures and timing results](../HOW-PRISM-WAS-BUILT.md) are from emulation.
- Both scoped soak rows passed. The host row performed 20,322 checks. A wrong progressive flag and a broken pause key in private copies each caused the intended test to fail.
- `make test-full` passed all 84 checks, with no skips. `make budget-check` left 5,120 bytes in big and emu, 7,168 in small and 6,144 resident in mega. The kernel build number stayed at 460 for this run. No kernel sources changed.
