# Floppy Flipper in a browser: one page, every table

`docs/flipper-page/index.html` opens in any browser, from the folder or from a server. The picker at the top
chooses a table, and the address says which (`#event-horizon`, `#640k`, `#escapement`), so a link opens it.

    python3 docs/plans/floppy-flipper/web/mkpage.py          # builds docs/flipper-page/ (about 20 s; name a table to build it alone)
    python3 docs/plans/floppy-flipper/web/mkpage.py --check  # is the checked-in page what this tree builds?
    node docs/plans/floppy-flipper/web/webcheck.js           # proves it in Chromium (about 6 minutes; Playwright). `webcheck.js play escapement`: a part, a table

| | |
|---|---|
| `shell/page.src.html`, `shell/shell.js` | the page: layout, picker, loop, keys, touch, sound's plumbing, scores. It knows nothing of any one table |
| `shell/sound.js` | the player: the game's sequencer, an OPL2 and a PC speaker, for any table's bank |
| `shell/kit.js` | what a table's glue may use |
| `shell/board.js` | what every table's display says round a game's scores: the bonus counted, the letters, the three best |
| `tables/<id>/table.js` | a table's glue |
| `tables/<id>/data.py` | what its data file is made of; `pagelib.py` has the shared parts |
| `mkpage.py` | builds `docs/flipper-page/`: the page, and one file a table |
| `webcheck.js`, `traces.py`, `soundref.py`, `kref.py`, `eref.py`, `boardref.py` | the check, and the references it holds the page to |

**The page is checked in and rebuilt on demand**: `make flipperpage` writes it, `make flipperpage-check`
(suite row `flipper-page`, soak) says whether it is behind the tables. Commit what `flipperpage` changed
with the change that moved it. The public copy is a claude.ai artifact made of these same four files;
it does not follow by itself, so publish them again after a rebuild.

**Loading.** The page is one small file with the shared engine (`../sim/ffsim.js`) and a picture of
each table. A table's own file is fetched by a `<script>` tag when it is chosen. A script tag works
from a folder, where `fetch` does not, and from an artifact made of several files. Publish
`docs/flipper-page/` as it is: `index.html` and the tables' files beside it. Nothing else is needed but a web font.

## Adding a table

1. Make `tables/<id>/` with a `data.py` and a `table.js`, and put `<id>` in `mkpage.py`'s `TABLES`.
2. Add its model's trace to `traces.py`, and its bank to `soundref.py`.
3. Run `mkpage.py <id>` and `webcheck.js`. Its `same`, `sound`, `play`, `scores` and `page` parts go through
   every table in the picker; where they need a table's own names (its robot, its states) there is
   a line that asks for the id, and `own()` at the top is what they ask of each table.

The id is the address: small letters, digits and hyphens. A table not in `TABLES` is not in the picker.

### A table's data: `data.py`

`NAME`; `CODE`, its scripts in order, the model first if it is not `ffsim.js`; `card()`, the
picker's picture (`thumb`); and `build()`, a dict for JSON. The dict is the table's own but for one
entry the page reads: `music`, `{snd: the bank, songs: {name: the song}}` in base64.

### A table's glue: `table.js`

It calls `Flip.table(id, {...})` once with:

| | |
|---|---|
| `load(data)` | a promise of the game: an object with the functions below |
| `accent` | two colours, a pressed button's and its edge's. White words go on the first |
| `act` | the key that is this table's own (plunger, Turbo): `name`, `bit`, `keys`, `game` (the keys under "Arrows nudge", if others), `does`; `short` and `tip` for the help page |
| `flippers` | what the left key works, and the right |
| `about`, `play` | a paragraph of HTML, and the lines of "How to play" |
| `touch` | a sentence for a phone, or none |
| `stats(g)` | the score line: `[[name, value], ...]`, always the same names |
| `goal(g)` | one sentence: what to shoot now |
| `any(g)` | the bit any other key stands for now, or 0. Leave it out if there is none |
| `extras(section, g, store)` | more closed sections, or none (640K's choice of ball) |
| `test(box, g, add)` | the panel for testing, or none. `add(title, [[label, function], ...])`. It may return a function that is called to keep the panel right |

**The game** is the whole table, 320 x 600 unless it says another `height`, and says which 200 lines of it the tube shows:

| | |
|---|---|
| `height` | its lines, if not 600 (ESCAPEMENT has 640) |
| `start(robot)` | a new game, played by a person or by the robot |
| `robot` | true while the robot plays |
| `run(dt, keys)` | that many seconds, with these keys down |
| `tap(bit)` | a key went down: it counts even if it is up again before the next step |
| `render()`, `paint(out)` | draw, then put 320 x `height` pixels in a `Uint32Array` |
| `top()` | the first of the 200 lines |
| `sway()` | pixels the tube's picture is pushed sideways by a nudge. Leave it out if it never is |
| `score()`, `ended()` | |
| `best` | the page sets it before a game; the table's displays read it |
| `S` | the model, with `score`, `balls` (3), `ball`, and `K`, its constants, with `TILT_MAX` |
| `rules` | set by the page: the options. A game says `FlipKit.rules(this.S, this.rules)` as soon as it has made a model |
| `board` | set by the page: see "The board" |
| `busy()` | true while a clip is up: a name is not asked for until it is over |
| `sound(...)` | set by the page. The game calls it with one of the messages below |
| `tune()` | the messages that bring a sound just turned on to where the game is |
| `enter()`, `show`, `showFor` | the show between games, if the table has one (and then the page's **Attract** button, which goes to it from anywhere). `show` is truthy while it runs; the robot plays after `showFor` seconds of it (26 if it does not say) |
| `openHelp(keys)`, `closeHelp()`, `turnHelp(by)`, `help`, `paintTube(out)` | the help pages, if it has them; `paintTube` fills 320 x 200 and answers true while one is up. `keys` is `[[what, which keys], ...]`: draw those and nothing else about keys |

The bits: 1 and 2 the flippers, 4 the table's own key, 8, 16 and 32 a nudge left, right and up.

**Sound** is told, never timed: `("song", name)` from its top; `("cut", name, flags)`, 1 at the
bar, 2 remember where this one was; `("back", 1)` to the one remembered; `("sting", name)` once
over it; `("fx", number)` by its place in the bank, with a strength after it
if it has one. A song with dresses (an order table a fitting: ESCAPEMENT's) takes the dress in the same message,
`("song", name, dress)` and `("cut", name, flags, dress)`: sent by itself, a bar could begin between the two and be read
out of a table that is not there. `("song", null)` is silence, `("fit", n)` another dress at the next bar. A bank of version 3 (640K's) also has
`("fit", 0 to 3)`, `("hang", ticks)` and `("fxlate", number)`.

### The board

`shell/board.js`, one a game, is `apps/flipper/ffhigh.inc` for the page (FLIPPER-SPEC 95): its words, places, letters
and levels on the 64 x 24 display, and its rule for a key. A table does this much:

| | |
|---|---|
| `if (board.draw(d)) return;` | before its own words, behind its clips. `d` is the display's 1,536 levels |
| `board.three(d)` | the page of the three, behind the last of its pages between games, when `board.has`. It answers true |
| `board.count(ball, score, bonus, mult, t, rate)` | at a ball's end, if the table has no page of its own for the bonus: `score` with it in, `t` the model's clock, `rate` its steps a second |
| `board.counts(t, held)` | then once an image, `held` until the next ball is served. True: a tick is to be heard |
| `board.left`, `board.score(d, n)` | what of a score is not counted yet; a score in the big letters, where the game has them |

Event Horizon counts its bonus so. 640K has its own page, and ESCAPEMENT has no bonus.

### The kit

`FlipKit`: `W`, `H`, `VIEW`; `line(y)`, the model's y as a line; `commas`, `b64`, `inflate`;
`Rolling`, the ball's roll; `Camera`, the owner's DEAD ZONE (`follow` a ball, `held` for one that
waits, `frame` a display for a clip; `new Camera(height)`); `Dots`, a 64 x 24 display, its words, and `page()`, a page of
them as a table's clips' tool writes it; `middle(n, pitch)`, where a line of n letters begins that stands in the middle, and `FRAME`,
the rows of a page with a score (FLIPPER-SPEC 107: no table reckons either for itself); `lampShow`, `helpPages`, `helpKeys`, `helpDraw`, the show's and the help's bytes read and a page drawn.

## What the page does for every table

- **Keys.** Two sets, as the game is to have: "Arrows flip", and "Arrows nudge", which are the
  game's keys. The list on the page, the help's first page and what a key does come from one table
  (`rows()` in `shell.js`), so none can say what another does not do.
- **Any key** starts a game when a robot, the show or a finished game is on, and is then let go. After a game it is a second
  and a half before one does, from the name's end if a name was asked for.
- **The three best scores**, with initials, as the game has them (FLIPPER-SPEC 95.3). A finished game's goes in at once, under
  the last name given; when GAME OVER has been said the display asks for three letters. The keys are the game's: the
  Shifts, the arrows and `/` change the letter, Space, Down or Enter takes it, a typed letter is itself (Z, M, P and H too),
  Backspace goes back, Esc or thirty seconds with no key end it. By touch the sides of the picture change the letter and its
  middle takes it, or the three buttons do. The robot's score and one helped from "For testing" are nobody's.
- **A best score is written as soon as it is one**, so a restart, a change of table or a closed page loses nothing. A game left
  before its end is kept only if it is the best, and with no name, for nobody was asked.
- **In the browser's storage**: `flipper.three.<id>`, `[[score, name], ...]`, best first, and `flipper.best.<id>`, the first of them.
  The second is what the page kept before there were three: a score found there and better than the three goes in
  front of them with no name.
- **The options that are the model's** (95.5): three or five balls, and a strict, normal or loose tilt. For every table, from the next
  game. With neither changed the model is not touched. The game's third, "The arrows flip", is the choice under "Keys".
- **A game you leave waits**, paused, until you come back to its table.
- **Between games** a table with a show runs it five seconds after the end, and then the robot plays.

## Event Horizon

The words, clips and sound map are read out of the game's own tables (`tools/fftable.py`,
`sfx.map`) at every build, so a rule's new words need no change here but a name in `data.py`'s
`words()` and a sentence in `GOAL`; both stop the build or the check if they are forgotten. The
Singularity's finale (FLIPPER-SPEC 94) is in the glue already and does nothing until the model
has it.

Left out: the old page's other cameras, the 70-step trial, the collision map, free look and the
debug line. The page draws at the screen's rate, where the game draws 35 images a second.

## 640K

`kpage.js`, `kprops.js` and `kpropsin.py` are copies of `../k640/page/`'s, byte for byte, and
`webcheck.js` says when they no longer are. Copy them again, build and check. `table.js` is the glue.

- **The show** is `../k640/ATTRACT.md`'s: the model's own state dressed up, a look a leg. The lamps' beat is `kshow.py`'s bytes; the
  pages, the legs and the 16 images a game waits are read out of `apps/flipper/ffk640t.inc`. It runs once through (31 s), then the robot
  plays; on the machine it goes on for ever. A game waits a little longer here than there when the chips have not all stood up again.
- **The help** is `../k640/khelp.py`'s five pages, each in its look. Only the colours are the page's: what is lit, awake and how
  far each run has got is the game's.
- `kref.py` plays the rule and draws the pages from the same tools, not from the bytes the page reads, and `webcheck.js stage 640k`
  holds the page to it: every image of the show, every pixel and colour of the help.

## ESCAPEMENT

`esim.js` is `../esc/`'s, its own bytes. The picture is `../clockwork/tower/out/escapement.json`, the pages of words
`../esc/clips/escenes.json`, the sounds `../esc/music/sfx.map`: all read at every build. What each run of colours shows is
the played page's (`../clockwork/tower/play.src.html`). The clock's dial is painted from behind, so seven is on the right.

- **The split palette** (FLIPPER-SPEC 111): the whole table is drawn at once, so `paint()` has two sets of colours and cuts
  at line 312. `webcheck.js stage` holds every line to its own end's, in the five looks.
- **The view for a clip.** Where no display can share a view with the ball, the view goes to the display nearest to it and
  is back when the ball moves (`clipLine()`): midnight mostly comes with the ball where neither is in sight, and the song
  is chosen on the display. The clip rule (`../sim/CLIPS-RULE.md`) had no case like it.
- **A riding ball is followed as a loose one is**, by its own speed. Kept in the zone as a held one, it rode out of the view
  when it turned on the rail.
- **Midnight's look goes before a song's**, as its music does. On the played page the song's stayed.
- **The show** is `../esc/ATTRACT.md`'s, the tower's dream of a night's work: the model's own state dressed up, an hour a leg. The lamps'
  beat, the pages and the legs are `eshow.py`'s, as the engine gets them (`tools/ffescshow.py`), and `data.py` holds `ffescq.inc` to
  them when it is there. It runs once through (41 s), then the robot plays; on the machine it goes on for ever.
- **The help** is `../esc/ehelp.py`'s chunk, read at every build, so its words and pictures come by themselves. A page has the
  colours of the one end of the table its pictures are of, and they turn while it stands; the game does not. The keys are the page's.
- **Midnight's lights** (`../esc/ROUND7.md`): what gives a stroke flashes or has the running arrows, and nothing else flashes.
- `eref.py` plays the show's rule and draws the help from the same tools, not from the bytes the page reads, and `webcheck.js stage
  escapement` holds the page to it: every image of the show, every pixel of the help.
