"""Compare Volt-format cycle pairs at the same RPM and gain, outside the game."""

import argparse
from pathlib import Path
import wave

RATE = 11111
CYCLE = 256
PAIR = 2 * CYCLE


def pull(pair):
    """One second rising from 1,500 to 3,600 rpm, one held, one on overrun."""
    phase = 0
    samples = bytearray()
    for i in range(3 * RATE):
        rpm = 1500 + 2100 * min(i, RATE) / RATE
        angle = phase >> 8
        coast, power = pair[angle], pair[CYCLE + angle]
        # Ease off over 128 samples at constant speed. Fade the ends only.
        load = min(1, max(0, (2 * RATE - i) / 128))
        level = min(1, i / 128, (3 * RATE - 1 - i) / 128)
        value = coast + load * (power - coast)
        samples.append(round(128 + (value - 128) * level))
        phase = (phase + round(65536 * rpm / (120 * RATE))) & 0xffff
    return samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bank', type=Path, help='raw unsigned 8-bit overrun/power pairs')
    parser.add_argument('output', type=Path, help='preview WAV')
    parser.add_argument('cars', type=int, nargs='*', help='zero-based slots, default all')
    args = parser.parse_args()
    data = args.bank.read_bytes()
    if not data or len(data) % PAIR:
        parser.error('expected whole 512-byte pairs')
    count = len(data) // PAIR
    if any(car < 0 or car >= count for car in args.cars):
        parser.error(f'car slots run from 0 to {count - 1}')
    if args.output.exists() and args.output.samefile(args.bank):
        parser.error('choose a separate output file')
    with wave.open(str(args.output), 'wb') as out:
        out.setparams((1, 1, RATE, 0, 'NONE', 'not compressed'))
        for car in args.cars or range(count):
            out.writeframes(pull(data[car * PAIR:(car + 1) * PAIR]))


if __name__ == '__main__':
    main()
