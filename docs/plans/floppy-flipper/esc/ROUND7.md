# ESCAPEMENT, the owner's notes from the game itself (2026-12-24)

Played off the disk of esc-disk 9bd9babca: "performance is pretty good! Played quite a bit." What they asked for, and
what it was settled as. This file is what game, page and help are all made to.

## 1. The job she asks for pays DOUBLE (a rule: new)

The owner took it that there is a bonus for doing the one she asks for. There was none: `ask` only pointed. It is the
better rule, and it gives the knock on her head a reason (she asks for another: you choose what is doubled).

- `job(i)` done while `ask` = i: **20,000** in place of 10,000 (twice that while a song plays, as all points are).
  Asked is judged as it stands BEFORE the next is asked for. Nothing else changes: the hour, the turn back, the cuckoo.
- Midnight, the counts and the order in which she asks stay.
- The display says it when it is paid: the hour's page (`oclock`, `oclock2`) shows the points of the job, 20,000 or
  10,000, where there is room for them; the job's own pages (`job1` to `job5`) say PAYS DOUBLE by turns with the count
  if they have the room, or the owl's page `hoot` does.

## 2. Midnight says what to hit

"STRIKE IT!": strike what? What counts is nearly everything but the wheels, the cups and the owl's head.

- **HIT THE LIGHTS.** `mstart`: MIDNIGHT! / HIT THE LIGHTS / 12 IN 45 SECS. `strike`: HIT ANY LIGHT and the seconds,
  the twelve cells as they are.
- It has to be TRUE: at midnight everything that gives a stroke has something lit or flashing at it, and nothing that
  does not. The three levers and the six keys flash already, and the arrows run. Look at each of the others: the mice (up
  again for midnight if they are down, or their sign lit), the ramp, the siding, the music box (its eye), the mouse
  run, the clock (its ring, or its eye). What gives none is dark: the cups, the wheels.
- The name of the thing stays "strokes" in the code; the help says "stroke" once, as what the clock does.

## 3. The help pages

- **The hour.** "The tower has stopped at seven" and then a job moves the clock: say so in one go. "The tower's clock
  stands at SEVEN. Five jobs take it to MIDNIGHT: each one done moves it on an hour."
- **Any order, and what she asks for.** "Do them in any order. The one the OWL asks for pays DOUBLE: the displays name
  it. Knock on her head and she asks for another."
- **The winding keys** are the least obvious thing on the table and are not shown. A picture of them, left wall and
  right, with a number, and "WIND THE SPRING: hit the brass WINDING KEYS in both side walls". Every one of the five
  jobs has its picture and its number; one page more if they need it.
- **Midnight**: "HIT THE LIGHTS": levers, winding keys, mice, the ramp and the siding, the music box, the clock.
- **The colours turn while a page stands**, as they do in the other two tables' help (FLIPPER-SPEC 66: "the palette's
  cycles turn while a page stands"): the wheels, the arrows, the lamps that flash.

## 4. The page has the game's attract and help

The owner: "looks like escapement needs an attract setup as well." The game has it (`ATTRACT.md`: the tower dreams of a
night's work, an hour a leg); the web page had none, nor help pages. Both come from the game's own data
(`tools/ffescshow.py`, `ehelp.py`), as the other two tables' do.
