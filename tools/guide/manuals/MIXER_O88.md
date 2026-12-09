# Mixer

Mixer adjusts the sound card's master volume and individual sources, such
as digital sound, FM music and CD audio. A stereo source has a balance
control; cards with bass and treble controls offer separate left and right
tone adjustments. The card determines which controls are available.

![Master volume in Mixer.](shot:mixer-window){full}

## Starting Mixer

Open the apps disk's `APPS` folder and double-click **MIXER.O88**.
Several Mixer windows can be open; they all control the same card and show
its current settings.

Mixer needs [[SOUND.DRV]] loaded and a compatible Sound Blaster mixer.
The 1.44MB, 1.2MB and 720KB apps disks, the everything set and the live
media carry it; the 360KB apps disk leaves it out. The system floppies leave
it out; the speaker beside the clock offers quick master volume separately.
The small system's apps disks omit Mixer because they do not load the sound
driver.

## Choosing a source

Click a source in the left-hand list. Grey names are unavailable on this
card. **Master** controls the overall output. **PCM** controls digital sound;
**FM / MIDI** controls the card's music input. CD, Line, Mic and PC Speaker
adjust those inputs where the card offers them.

**Aux B** appears on ESS AudioDrive cards (ES688, ES1688, ES1868 and
ES1869). It is the card's second auxiliary input. Most of these cards
connect it to the wavetable header, so a MIDI module played through the
MPU-401 port is silent until Aux B is turned up. It sets the same level as
`ESSVOL /A:` in DOS. On these cards, the CD row adjusts the first auxiliary
input, Aux A.

![PCM selected on a mono mixer.](shot:mixer-pcm){right}

Click a scale or drag its thumb. Changes take effect immediately. The
thumb follows the requested percentage smoothly. Older cards still apply
the nearest hardware level. Arrow keys adjust by one percent. The control
keeps your chosen position until the source or its hardware setting changes.

For stereo sources, **Level** changes both sides together and **Balance**
moves the sound left or right. Equal sides put balance in the middle. A mono
source shows **Balance: mono**.

**Bass** and **Treble**, when present, show **Left tone** and **Right tone**.
Their flat setting is 53%; lower values cut and higher values boost.

## Keys

| Key | What it does |
|---|---|
| Up / Down | Select the previous or next available source |
| Tab | Switch between level and balance, or the two tone controls |
| Left / Right | Lower or raise the selected control |
| Home / End | Set the selected control to its minimum or maximum |

The `>` beside Level or Balance identifies the keyboard control. On a mono
source the keyboard stays on Level.

## The Mixer menu

| Item | What it does |
|---|---|
| About Mixer | Show the program's information card |
| Close | Close this Mixer window |

![Mixer's information card.](shot:mixer-about){left}

Any key or a click dismisses the information card.

## Good to know

Mixer writes no settings file. Closing its window leaves the card at the
chosen levels. They stay there when the sound driver is unloaded, and
while a DOS session runs. If the driver is unavailable, Mixer says **Mixer unavailable**
and directs you to load Sound on the Control Panel's Drivers page.

The PC Speaker input is the card's input from that speaker, where connected.
These controls do not change a built-in speaker or Covox independently of
the sound card.
