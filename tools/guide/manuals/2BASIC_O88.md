# 2BASIC

2BASIC runs BASIC programs in a window. Type a line with a number in front
of it to store it in the program, `LIST` to see the program and `RUN` to run
it. A line without a number runs at once. Programs can draw, play sounds,
show message and input boxes, and build a small form of buttons and check
boxes.

![Blackjack, one of the three games on the disk, on VGA.](shot:2basic-blackjack)

## First commands

- `HELP` lists the commands, and `HELP PRINT` shows one with an example.
- `10 PRINT "HELLO"` stores a line; `LIST` shows the program; `RUN` runs it; Esc or Ctrl+C stops it.
- `SAVE "NAME"` and `LOAD "NAME"` write and read NAME.BAS. `NEW` clears the program.
- `LOAD "\GAMES\BLACKJAK"` then `RUN` plays Blackjack. On the live USB and CD the path starts `\2BASIC\GAMES`.

## Limits

Whole numbers from -32,768 to 32,767, up to 288 program lines, one form of
up to 12 controls and one resource pack at a time. The full command
reference is `COMMANDS.TXT` in the project's source.

2BASIC was written by techdistractions.
