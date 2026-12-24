# Floppy Flipper: pictures for its pull request

Every picture and every sound here is the game that ships (the disks `make flipperdisk` builds), running on MartyPC, a
cycle-accurate 4.77 MHz 8088: an XT with a VGA, and 5150s with a CGA and a Hercules, each with a Sound Blaster (its
AdLib half is what the game plays). It runs here at the speed it has there.

**Who plays.** A program, not a person. It reads where the ball is out of the machine, looks a few seconds ahead in the
game's own rules, and presses the real keys: both Shifts and Space. So it aims better than anyone does. Nothing is
written into the game: no state was staged, no run was retried from a saved point, no frame was changed. The player has a
seed. EVENT HORIZON's and 640K's is the first there is; ESCAPEMENT's was picked of four tried in the model, and its player told
to look less hard, because at its best it is through a night in 40 seconds. The three VGA films were recorded twice: the first
set was dropped because the camera sometimes caught a picture before the ball was fully drawn, not for how it was played.

**What was cut** is in the last column. The films of a whole goal are uncut.

**What the pictures are.** The card's own finished frame, every second one on the VGA (the game draws there at half its 70 Hz) and
every one on the other two. They are made bigger by whole numbers: 5 x 6 on the VGA and the CGA, which is a 4:3 monitor's
shape, and 2 x 3 on the Hercules, near it. The GIFs are smaller and show 9 to 25 pictures a second, at the game's own speed. A CGA's and a Hercules's
black border is left out. 640k-cga.mp4 was taken on a MartyPC built with its CGA debug marks off (`debug_draw`): the stock
one draws red dashes over a 640 x 200 picture while the program writes to the card.

## Films (H.264 with the machine's own sound: AdLib music, speaker effects)

| file | what it shows | card | length | size | staged, retried or cut |
|---|---|---|---|---|---|
| `event-horizon.mp4` | EVENT HORIZON, the whole goal: HORIZON spelled three times, three probes locked, the Singularity, its jackpots, the hole taking each probe, the total | VGA, XT | 132 s | 10.6 MB | One game from the first plunge, uncut. Nothing staged |
| `640k.mp4` | 640K, the whole goal: from the green screen to four, sixteen and 256 colours, all fifteen cards, the five programs, then BOOT: os8088 is up and every shot pays ten times, to its end | VGA, XT | 275 s | 20.1 MB | One game from the first key, uncut. Nothing staged |
| `escapement.mp4` | ESCAPEMENT, two nights: five jobs, midnight's twelve strokes, the tower runs; then night two and its midnight. Mountain King on night one, Grandfather's Clock on night two | VGA, XT | 108 s | 13.1 MB | One game from the first pull, uncut. Nothing staged |
| `event-horizon-cga.mp4` | The third lock, the Singularity and its total | CGA, 5150 | 63 s | 5.8 MB | The last minute of a whole game played for it; nothing staged, the first 74 s left out |
| `event-horizon-herc.mp4` | The same on a Hercules | Hercules, 5150 | 48 s | 4.9 MB | The last 48 s of a whole game; nothing staged, the first 66 s left out |
| `640k-cga.mp4` | The VIDEO cards on a CGA: black and white, then three palettes; the first program | CGA, 5150 | 60 s | 6.0 MB | The first minute of a game. Nothing staged |
| `640k-herc.mp4` | The VIDEO cards on a Hercules: more light each time; DEBUG | Hercules, 5150 | 60 s | 6.3 MB | The first minute of a game. Nothing staged |
| `escapement-cga.mp4` | One whole night, midnight in its own palette | CGA, 5150 | 65 s | 5.7 MB | One game from the first pull, uncut. Nothing staged |
| `escapement-herc.mp4` | One whole night, with a turn back: time runs backwards and the lost ball returns | Hercules, 5150 | 68 s | 5.9 MB | One game from the first pull, uncut. Nothing staged |
| `opening-from-the-desktop.mp4` | The disk opened, the program's window, its options, each table's picture, 640K loaded (from a 720KB floppy, at its real speed) and its attract show | VGA, XT | 82 s | 5.3 MB | Uncut. The pointer is moved and clicked by the script |

## Loops (GIF, at the game's own speed)

| file | what it shows | card | length | size | staged, retried or cut |
|---|---|---|---|---|---|
| `eh-skill-shot.gif` | A pull aimed at the blinking lane, and in | VGA | 4.7 s | 1.8 MB | event-horizon.mp4's game |
| `eh-ramp-jackpot.gif` | The ramp, and down the wire to the flipper: a jackpot in the Singularity | VGA | 3.1 s | 2.1 MB | the same game |
| `eh-lock.gif` | A probe locked in the hole, its clip | VGA | 4.3 s | 1.7 MB | the same game |
| `eh-singularity.gif` | The third lock: the table goes dark, the disk turns backwards and changes colour, the first probe is let go | VGA | 6.4 s | 2.3 MB | the same game |
| `eh-bumpers.gif` | Hawking Radiation: every bumper hit pays more | VGA | 4.7 s | 1.5 MB | a game played for its modes |
| `eh-lights-out.gif` | Lights Out: only the lamps and the disk | VGA | 3.8 s | 2.3 MB | the same |
| `eh-attract.gif` | The attract show, up the table and down: it joins | VGA | 11.4 s | 2.4 MB | half size |
| `640k-two-video-cards.gif` | Two VIDEO cards: green, four colours, sixteen | VGA | 6.1 s | 0.9 MB | 640k.mp4's game |
| `640k-256-colours.gif` | The third: 256 colours | VGA | 3.6 s | 1.0 MB | the same game |
| `640k-a-disk-read.gif` | A disk in drive A | VGA | 4.1 s | 0.7 MB | the same game |
| `640k-the-processor-halts.gif` | The processor struck to HLT: the machine stops | VGA | 3.6 s | 0.6 MB | the same game |
| `640k-boot.gif` | The system disk boots os8088 on the display | VGA | 5.4 s | 1.4 MB | the same game |
| `640k-cga-video-cards.gif` | Two VIDEO cards on a CGA: black and white, then two of its palettes | CGA | 6.8 s | 0.6 MB | 640k-cga.mp4's game |
| `640k-turbo.gif` | Turbo on: the ball turns to phosphor, everything is quicker | VGA | 4.6 s | 1.6 MB | a game played for its Turbo card |
| `esc-the-music-box.gif` | The music wakes; a song chosen with the flippers, and the table takes its colours | VGA | 5.7 s | 2.1 MB | escapement.mp4's game |
| `esc-the-railway.gif` | Up the ramp, over the points, round the clock | VGA | 3.4 s | 2.4 MB | the same game |
| `esc-mountain-king.gif` | The King's red look; the clock is started | VGA | 5.0 s | 2.0 MB | the same game |
| `esc-midnight.gif` | The last job, and midnight | VGA | 5.4 s | 1.4 MB | the same game |
| `esc-the-tower-runs.gif` | The twelfth stroke: the tower runs | VGA | 5.0 s | 1.9 MB | the same game |
| `esc-time-turned-back-herc.gif` | Time turned back | Hercules | 6.6 s | 1.7 MB | escapement-herc.mp4's game |

## Stills (PNG)

| file | what it shows | card | length | size | staged, retried or cut |
|---|---|---|---|---|---|
| `eh-top-lanes.png`, `eh-lock-is-lit.png`, `eh-lights-out.png`, `eh-probe-2-of-3.png`, `eh-singularity-total.png` | EVENT HORIZON | VGA |  |  | frames of the games above |
| `eh-cga.png`, `eh-herc.png` | EVENT HORIZON | CGA, Hercules |  |  | the same |
| `640k-mono.png`, `640k-four-colours.png`, `640k-sixteen-colours.png`, `640k-256-colours-recalc.png`, `640k-screen-saver.png`, `640k-os8088-is-up.png` | 640K, a card at a time | VGA |  |  | the same |
| `640k-cga.png`, `640k-herc.png` | 640K | CGA, Hercules |  |  | the same |
| `esc-choose-a-song.png`, `esc-the-railway.png`, `esc-mountain-king.png`, `esc-hit-any-light.png` | ESCAPEMENT | VGA |  |  | the same |
| `esc-cga.png`, `esc-herc.png` | ESCAPEMENT at midnight | CGA, Hercules |  |  | the same |
| `window-vga.png`, `window-640k-vga.png`, `window-escapement-vga.png`, `options-vga.png` | The program's window on the desktop, and its options | VGA |  |  | the disk of three tables |
| `window-cga.png`, `window-herc.png` | The window | CGA, Hercules |  |  | the same |
| `eh-help.png`, `640k-help.png`, `esc-help.png` | A help page of each table (H) | VGA |  |  | as shown |
| `high-score-initials.png` | The letters of a high score, given with the flippers | VGA |  | 0.0 MB | a real game let go: the plunger worked, no flipper |
| `*-poster.png` | A picture to show for each film before it plays |  |  |  |  |

## Making them again

    make marty && make && make flipperdisk
    python3 tests/flipper/ffmedia.py all            # hours, mostly encoding: every take, then every file here
    python3 tests/flipper/ffmedia.py take eh-vga    # one take, into build/ffmedia/
    python3 tests/flipper/ffmedia.py make eh-lock.gif event-horizon.mp4      # files, out of the takes

It needs node, ffmpeg, Pillow and numpy. The player's seed is fixed, so a take of the same build is the same game or nearly.
For `k640-cga`, `OS88_MARTY_BIN=` names a MartyPC with `debug_draw: false` in `crates/marty_core/src/devices/cga/mod.rs`.
