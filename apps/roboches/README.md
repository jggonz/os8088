# RobotChess

Animated black-and-white vector BattleChess for os8088 (SPEC.md §142).

## Robots & Signature Capture Attacks

- **Pawn (Sentry Bot):** Laser Cutter Zap
- **Rook (Fortress Mech):** Siege Cannon Salvo
- **Knight (Strider Mech):** Rocket Lance Charge
- **Bishop (Arc Priest):** Tesla Lightning Strike
- **Queen (Sovereign Mech):** Orbital Beam & Blade
- **King (Overlord Mech):** Seismic Hammer Smash

## Voices

Each robot has a personality and speaks in its own voice: a line when you pick
it up, a battle cry when its capture begins, and the Overlord calls
"Check." and "Checkmate!". The clips were rendered from text with eSpeak NG.
`S` turns them off with the other sounds. kern_small has no speech, and a
machine without 44 KB to spare plays silently.

## Sound Blaster and AdLib

With a Sound Blaster (SOUND.DRV loaded, the Sound Blaster tier chosen on the
Control Panel's Sound page), the robots speak through the card, and the game
keeps moving while they talk. Every capture also has sampled effects: each
robot's own weapon, the clank of the blow and the blast when the loser breaks
apart, along with footsteps, servo whirrs, the check alarm and the checkmate
power-down. A voice and an effect play together. The effects need about 36 KB
of free memory beside the voices.

With an AdLib, or the FM tier on a Sound Blaster, the effects are FM
instruments and the voices use the PC speaker. With no card, the robots speak
through the PC speaker and the effects are beeps.

| Robot | Personality | Picked up | Attacks |
|---|---|---|---|
| Sentry Bot | eager rookie | "Sentry ready!" | "Zap!" |
| Strider Mech | hotshot | "Strider, jumping!" | "Lance charge!" |
| Arc Priest | eerie prophet | "Current flows." | "Feel the lightning!" |
| Fortress Mech | stoic tank | "Fortress ready." | "Fire!" |
| Sovereign Mech | regal commander | "As I command." | "Orbital strike!" |
| Overlord Mech | menacing ruler | "Overlord." | "Kneel!" |

## Control panel

The right-hand panel has raised black-and-white push buttons: `UNDO`, `NEW`,
`ANIM` (battles), `FULL` (full screen), `INV` (invert) and `SND` (sound). A
button that is on is drawn pressed in.

## Controls

- **Mouse:** Click a friendly robot to select, click a highlighted target square to move or attack. Click during a battle cinematic to skip it.
- **Keyboard:** Arrow keys move the board cursor; `Enter`/`Space` selects or moves.
- **`F` / `Alt+Enter`:** Toggle Full Screen (`Esc` exits Full Screen).
- **`I`:** Toggle Invert Monochrome (white vectors on black vs black vectors on white).
- **`B`:** Toggle Battle Cinematics on/off.
- **`S`:** Toggle Sound on/off.
- **`U`:** Undo last move.
- **`N`:** New game.
- **`Q` / `R` / `B` / `N`:** Choose promotion piece when a pawn reaches the last rank.
