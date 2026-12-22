# Music Wire: MIDI files

Contract: SPEC.md 147.12. Diary: docs/HOW-MUSWIRE-WAS-BUILT.md, section 11.
The server half is in os8088-web (`src/midi.js`, `tools/mutopia.py`).

**The ask (the owner, 2026-12-21):** can Music Wire stream MIDI files too, and
can we store them cheaply in our own Cloudflare store instead of proxying?

**Decisions**

- The library is the Mutopia Project's, whole and uncurated, because each of
  its files carries a licence that lets us serve it. midi-archive.com was
  asked for and is NOT in it: it states no licence, and most of it is
  commercial music.
- Old copies of Music Wire never see a MIDI file. Only the new sources list
  them.
- The engine is MIDIRack's, included. MIDIRack's own bytes do not change.
- No output setting: FM, else MPU-401, else the speaker's one square wave.

## Stories

- [x] **1. The store.** Someone with a network card can list, search and fetch
  MIDI files from os8088.com without another site being asked. *Checked:*
  `node --test test/` in os8088-web; every object's SHA-256 is in
  `data/mutopia.json`.
- [x] **2. The shared engine.** MIDIRack's clock, real-time pass, output
  numbers and table expansion are files two packages can include. *Checked:*
  `build/midirack.bin` compared byte for byte, `os88midi.py check`.
- [x] **3. Play.** Choose a MIDI shelf, press Play, and hear it while the
  desktop stays usable: pause, resume, next, previous, the end. *Checked:*
  `tests/muswire.py` step 16, on an FM chip and on a machine with no card, on
  kern_big (QEMU) and kern_mega (86Box).
- [x] **4. Credit.** The strip names the licence and whoever typeset the piece.
  *Checked:* screenshots on VGA, EGA, Hercules and CGA.
- [x] **5. Speed.** A 4.77 MHz 5150 plays the densest usual pieces on time.
  *Checked:* MartyPC, 120 samples a song, never behind.
- [ ] **6. MPU-401.** The arm is MIDIRack's code and is not exercised here: no
  test machine has both a network card and an MPU-401 without an FM chip.
- [ ] **7. Ship.** The website is deployed first, then Music Wire's record in
  the Wire's `music` catalog is rebuilt. Both wait for the owner.
