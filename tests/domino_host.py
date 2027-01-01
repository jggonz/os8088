#!/usr/bin/env python3
"""Cuban Dominoes' host tests (SPEC.md 152): apps/domino/hosttest/t_*.c over the
shipped rules and cable C, in a private directory. `make dominohost` is the same."""
from pathlib import Path
import subprocess
import sys
import tempfile

HOST = Path(__file__).resolve().parents[1] / 'apps/domino/hosttest'


def main():
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        for src in sorted(HOST.glob('t_*.c')):
            exe = Path(tmp) / src.stem
            subprocess.run(['cc', '-O1', '-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                            '-o', str(exe), str(src)], check=True)
            print('==', src.stem, flush=True)
            bad |= subprocess.run([str(exe)]).returncode
    print('FAIL' if bad else 'PASS')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
