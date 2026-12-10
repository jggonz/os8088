# RobotChess

RobotChess is chess played by robots. Every piece is an animated robot drawn
in black and white, and each kind has its own personality and voice. When
one piece takes another, the board gives way to a Battle Stage where the
attacker uses its signature weapon on the defender. You can play the
computer at three levels, play a friend at the same PC, or watch the robots
play each other.

![A game after 1. e4 d5 2. exd5, with the control panel on the right.](shot:robochess-board)

## Starting RobotChess

Double-click **ROBOCHES.O88**. It is on the second 360 KB games disk, and
on a disk of its own. It runs on VGA, EGA, CGA and Hercules screens, and can
fill the screen (**F**). Speech needs about 44 KB of free memory; without it
the game plays silently.

## Sound

With a Sound Blaster, the robots speak through the card and the game keeps
moving while they talk. Each capture has sampled effects: the attacker's own
weapon, the clank of the blow and the blast as the loser breaks apart, plus
footsteps, servo whirrs, the check alarm and the checkmate power-down. A
voice and an effect play together. The effects need about 36 KB of free
memory beside the voices.

With an AdLib, the effects are FM instruments and the robots speak through
the PC speaker. With no sound card, the robots speak through the PC speaker
(the game pauses while they talk) and the effects are beeps.

## The robots

| Piece | Robot | Personality | Capture attack |
|---|---|---|---|
| Pawn | Sentry Bot | eager rookie | Laser Cutter Zap |
| Knight | Strider Mech | hotshot | Rocket Lance Charge |
| Bishop | Arc Priest | eerie prophet | Tesla Lightning Strike |
| Rook | Fortress Mech | stoic tank | Siege Cannon Salvo |
| Queen | Sovereign Mech | regal commander | Orbital Beam & Blade |
| King | Overlord Mech | menacing ruler | Seismic Hammer Smash |

A robot speaks when you pick it up, shouts its battle cry when a capture
begins, and the Overlord calls "Check." and "Checkmate!".

## Playing a move

Click one of your robots, then click the square to move it to. The robot
walks there. With the keyboard, move the cursor with the arrow keys and
press **Enter** or **Space** to pick up and to put down. Clicking another of
your robots changes your choice.

When a pawn reaches the last rank, the panel asks which piece it becomes:
press **Q**, **R**, **B** or **N**.

All the rules of chess apply: castling, en passant, check, checkmate,
stalemate, the fifty-move rule and a draw when neither side can mate.

## Battles

A capture opens the Battle Stage: the two robots face each other and the
attacker strikes. The title names the attack. Press **Space** or click to
skip to the end, or turn battles off with **B** or the **ANIM** button.

![The Sentry Bot's Laser Cutter Zap on the Battle Stage.](shot:robochess-battle)

## The control panel

The panel on the right shows whose move it is, a portrait of the robot in
charge (the attacker during a battle), the level and the move number, and
the last moves with the pieces each side has taken. Its buttons do what
their keys do:

| Button | Key | What it does |
|---|---|---|
| UNDO | U | Takes back the last move (against the computer, your last move and its reply) |
| NEW | N | Starts a new game |
| ANIM | B | Battles on or off |
| FULL | F | Full screen or a window (Esc returns to the window) |
| INV | I | Swaps black and white |
| SND | S | Sound and speech on or off |

A button that is switched on is drawn pressed in.

![Invert (I) swaps black and white across the board and the panel.](shot:robochess-inverted)

## The Game menu

| Item | Key | What it does |
|---|---|---|
| New Game | N | Starts again |
| Undo Move | U | Takes back the last move |
| 1P vs AI (White) | | You play White against the computer |
| 1P vs AI (Black) | | You play Black against the computer |
| 2 Players | | Two people take turns at one PC |
| Robot Demo | | The computer plays both sides |
| Level: Scout, Tactician, Overlord | | How hard the computer plays |

## The View menu

| Item | Key | What it does |
|---|---|---|
| Full Screen / Windowed | F or Alt+Enter | Fills the screen or returns to a window |
| Invert | I | White robots on black, or black on white |
| Battles | B | Battle Stage on or off |
| Sound | S | Sound and speech on or off |

## Files

RobotChess remembers Invert, Battles, Sound and the level in
`SYSTEM\APPDATA\ROBOCHES.CFG`.

## Good to know

- On a 4.77 MHz PC a robot's walk runs at about ten frames a second and a
  battle takes about six seconds. Skip a battle with **Space**, or turn
  battles off.
