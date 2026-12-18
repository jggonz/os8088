#!/usr/bin/env python3
"""Prepare an optional Volt Rally menu recording from a local audio file.

After make voltdisk, run once for each screen. Full songs suit a hard disk.
For a floppy, select short passages with --start and --seconds. The output
folder is private to this build and never used by the standard disk targets.
"""
import argparse
from pathlib import Path
import subprocess

RATE = 22222
BLOCK = 8192


def convert(source, output, start, seconds):
    # Keep the decoded recording's rate. Trim to complete disk transfers
    # for excerpts, pad a full song's final block with unsigned silence.
    args = ['ffmpeg', '-v', 'error', '-nostdin', '-ss', str(start), '-i', source,
            '-map', '0:a:0', '-af', f'aresample={RATE}:ochl=mono:osf=flt,volume=0.60',
            '-f', 'u8']
    if seconds is not None:
        args += ['-t', str(seconds)]
    data = bytearray(subprocess.check_output(args + ['-']))
    if seconds is not None:
        if len(data) + 1 < int(seconds * RATE):
            raise ValueError('Requested passage extends beyond the recording')
        del data[len(data) // BLOCK * BLOCK:]
    if len(data) < 4 * BLOCK:
        raise ValueError('Select at least 32 KiB of audio (1.48 seconds)')
    # Short ramps prevent a click at the join without fading the first beat.
    ramp = RATE // 200
    for i in range(ramp):
        for j in (i, -1 - i):
            data[j] = 128 + round((data[j] - 128) * i / ramp)
    data.extend(b'\x80' * (-len(data) % BLOCK))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)
    print(f'{output}  {len(data):,} bytes  {len(data)/RATE:.3f} seconds')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('screen', choices=('title', 'garage'))
    parser.add_argument('source', type=Path)
    parser.add_argument('--start', default=0, type=float, help='start in seconds')
    parser.add_argument('--seconds', type=float, help='maximum length of excerpt')
    parser.add_argument('--out', type=Path, default=Path('build/volt-local'))
    args = parser.parse_args()
    if args.start < 0 or (args.seconds is not None and args.seconds <= 0):
        parser.error('Use a nonnegative start and positive duration')
    try:
        convert(args.source, args.out / (args.screen.upper() + '.PCM'),
                args.start, args.seconds)
    except (OSError, ValueError, subprocess.CalledProcessError) as err:
        parser.error(str(err))


if __name__ == '__main__':
    main()
