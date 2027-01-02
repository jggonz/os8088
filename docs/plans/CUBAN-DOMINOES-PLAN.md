# Cuban Dominoes: delivery plan

The brief (owner, 2027-01-01): a fully graphical Cuban dominoes game with its
graphics inside the package, after the supplied *La Esquina* mockup but with
more room for the board. Monochrome layout and pictures on CGA and Hercules.
Double nine. Two players over a null modem, as WireBall and WireFleet have.

The binding contract is SPEC.md §153. The diary is
[HOW-CUBAN-DOMINOES-WAS-BUILT.md](../HOW-CUBAN-DOMINOES-WAS-BUILT.md).

- [x] **Table:** I see the Havana street, the racks, the line and my tiles on VGA,
  EGA, Hercules and CGA, each with a layout made for it.
  *Evidence:* `dominovga`, `dominoega`, `dominoherc`, `dominocga`, `dominosmall`.
- [x] **Play:** I play a whole match with a computer partner against two computer
  rivals, by keyboard or mouse, and it scores as §153.1 says.
  *Evidence:* `dominohost`; the walk in each row above, mouse included.
- [x] **Two computers:** we join over a null modem as partners or as rivals. A pulled
  cable pauses the match and it goes on afterwards.
  *Evidence:* `dominohost`, `dominolink`, `dominolinkmega`.
- [x] **Around it:** title screen, options, help, sound, and my match is there when I return.
  *Evidence:* the same rows: options and match read back after a restart.
- [x] **Friends here:** two to four people play at one computer, in any chairs, and nobody sees
  another's tiles.
  *Evidence:* `dominoshared`, `dominosharedcga`; both fail with the tiles left up.
- [x] **The window:** I see who can play and how to set it up, step by step, in pictures.
  *Evidence:* the same rows, by mouse and keys; `dominolink` for the cable steps.
- [x] **The title fades in** behind a menu that works at once.
  *Evidence:* the adapter rows start from the menu before the picture is whole.
- [x] **Acceptance:** rules and protocol on the host, the package on every adapter,
  two guests on a cable, the soak rows and `test-full`.
  *Evidence:* all eight `domino*` rows, `make`, and `test-full` (83 passed, 1 skipped), 2027-01-01.
  kern_mega runs the match and the shared table under Bochs (`mega-dominovga`, `mega-dominoshared`).
  Not covered: real hardware.

Distribution (owner's decision, 2027-01-01): The Wire, and no release disk.
`make dominodisk` builds a 360 KB disk for local use.
