# NO CARRIER: the ball

The two faces of the PC's character set, 1 and 2, first drawn for 640K. The
owner: "more of an internet thing - that might be usable (maybe with a
recolor?) for no carrier". Three recolours, in the colours a board would have
sent them in.

![on the table](out/on-the-table.png)

Two rows for each scene (the first face, then the second), over ten places from
the city down to the bed. They can be played in `../../retro/play.html`.

| | colours | verdict |
|---|---|---|
| 1 | yellow and blue (1Eh) | bright, and the @ beside it is yellow too. But it **is** the internet's smiley, its blue half sinks a little into the night, and yellow is the colour of the lamplit hall |
| **2** | **the terminal's green (0Ah)** | **my pick** |
| 3 | white, and white on red (0Fh, 4Fh) | the easiest to find of the three. But red is already the phone, the roofs and the rug, and white is the clean modern face again |

**Why green.** It is the colour of this table's own displays, so the ball looks
like a character that has got out of one. No large thing in the city, the town or
the bedroom is green, so it stands clear in all three and in all three scenes. And
green undoes the smiley: it reads as a character on a screen. Its second face is
dark with a lit rim, which is the character the other way round.

- **Struck,** both halves flash and cool over a third of a second: 6 colours a step
  at most, on VGA only. In the darker half that is easy to see.
- **One palette.** NO CARRIER never remaps its colours, so there is one set of 16.
- **Real CGA:** white and cyan. **Hercules:** white and a quarter tone. The faces survive on both.
- Frames, sizes and JSON are as 640K's: `out/nc-ball-N.json`, 28,536 bytes on VGA.

**Weak:** the darker half is the quieter one over the skyline. Over the lit score
display it is green on green, and only its edge parts it. The halves differ less than yellow and blue do, so the roll is
a little softer. The table has no CGA or Hercules plate yet, so the ball was not looked at on them.

**The other candidate: phosphor**, 640K's glowing ball with its new pattern, green offline, cyan online and red
when Mom picks up. It is in the page's chooser here; its pictures are `../../k640/ball/out3/on-no-carrier.png`.

`python3 nball.py` rewrites `out/`. The drawing is `../../k640/ball/kball.py`'s.
