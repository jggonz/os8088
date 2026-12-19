---
name: engine-sounds
description: Design, tune and audition vehicle engine sounds for os8088 games. Use for Volt Rally engine changes or a new game's RPM, shift, throttle and overrun sounds using Antonio-R1's generator and Sound Blaster PCM.
---

# Make a four-stroke engine respond to the driver

Read the [shared skill guide](../../../docs/AGENT-SKILLS.md). Use
[Volt Rally's build diary](../../../docs/HOW-VOLT-WAS-BUILT.md#rendering-the-engines)
as the worked example. For another game, identify its speed, throttle,
brake, gear and airborne signals and its audio budget first. Keep changes
local to the requested package. The examples below run from the repo root.

## Render a repeatable starting point

Use the [host renderer](../../../tools/voltengine.mjs) and the pinned
[generator](https://github.com/Antonio-R1/engine-sound-generator).
The renderer checks the worklet hash and seeds its noise per car. Use a
dedicated clone or an existing checkout at that revision. Only authoring
needs Node. Keep the clone, temporary renders and previews under `build/`.

```sh
mkdir -p build
git clone https://github.com/Antonio-R1/engine-sound-generator build/engine-sound-generator
git -C build/engine-sound-generator checkout --detach c76c5adb9e63f5a54fb0def3b97e8e0ac1a7dea1
node tools/voltengine.mjs build/engine-sound-generator > build/engines.inc
cmp build/engines.inc apps/volt/art/engines.inc
```

Confirm the baseline matches before tuning. Change the renderer and
regenerate into scratch. Render twice and compare the two files before
replacing the shipped include. Review which cars changed. Garage order
selects both the noise seed and the 512-byte slot at runtime.

## Tune one thing at a time

- **Firing rhythm.** A four-stroke cycle spans two turns. At 3,600 rpm it
  repeats 30 times per second, giving 1,470 samples at 44.1 kHz. Start
  with cylinder count and firing order. If a V8 sounds like four paired
  hits, check the mean crank jitter and the unequal paths to each bank.
- **Tone.** Vary intake, header and pipe delays in samples, then muffler
  lengths. Listen at the same RPM and level. If feedback runs away, reduce
  reflection before normalizing. Treat these as sound-design choices unless
  you have measurements for the vehicle.
- **Load.** Discard startup, fold whole cycles at the same crank angles
  and filter the periodic signal before shrinking it to 256 values. Mix
  intake, block and exhaust from the same render twice. Give power more
  exhaust and overrun more block at a lower level. Center both on unsigned
  silence (128) and leave headroom. Store overrun first, power second.
  Shared phase makes lifting off the throttle sound continuous.

## Listen before booting

Assemble just the bank and use the [preview tool](scripts/audition.py).
This example compares the Trans Am (1) with the M3 (5). Omit the slot
numbers to hear every car in order.

```sh
nasm -f bin -w+error -o build/engines.pcm build/engines.inc
python3 .agents/skills/engine-sounds/scripts/audition.py build/engines.pcm build/compare.wav 1 5
```

Each car gets three seconds at a common gain. Listen for a smooth rise
from 1,500 to 3,600 rpm, a steady pull, then a clear drop in volume and
change in tone at the same pitch. A regular click suggests a bad loop
seam or DC offset. A click only on lift suggests mismatched phase or an
abrupt load change. This preview isolates timbre. Check shifts, limiter,
timing and effects in the guest.

## Connect the game and verify it

- Read SPEC.md §§34.5.3 and 145.2 and trace `audio_tick` in
  [audio.inc](../../../apps/volt/audio.inc) into
  [engine.inc](../../../apps/volt/engine.inc). Derive pitch from the
  simulation clock, gear and speed. Compute the 16-bit phase increment as
  `round(65536 * rpm / (120 * sample_rate))`. Keep phase through shifts.
  Smooth pitch and blend load independently so a lift is audible before
  speed falls. Check the jump, limiter and stopped states separately.
- On the XT, precompute the intermediate load tables once. Volt uses
  11,111 Hz mono, a 4 KiB ring and 256-byte blocks. Publish whole blocks
  after writing them, handle 16-bit counter wrap and close the stream
  before freeing it. Test contention with menu audio and FM fallback on
  refusal. Budget both the stored pairs and the live claim on each display.
- For Volt, build with `make marty voltdisk build/mega.img`. Include
  `-k voltaudio -k voltpcm` in the final `python3 tools/os88test.py soak`
  selection. Check actual output at rest, under power and on lift, plus
  mute, pause, retry and exit. Measure frames, physics steps and DMA
  underruns during the same active interval on the Sound Blaster 5150.
- For gameplay evidence, `python3 tests/volt.py voltmega --videos 4`
  records Ferry Point GT under `build/volt-video/`. The
  [recorder](../../../tests/voltreplay.py) clocks frames against QEMU's
  combined SB16 and AdLib WAV. For an A/B comparison use the same car,
  course, inputs and **one shared gain**. The stock recorder normalizes
  each movie separately, so use the same fixed gain on both raw captures
  when comparing loudness. Listen to the encoded clips before sharing.
