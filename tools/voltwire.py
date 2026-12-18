"""Stage each Volt edition and each add-on separately for The Wire (§92)."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def bundle(dest, source):
    tool = Path(__file__).with_name('os88wire.py')
    name = source.name.upper()
    output = dest/(source.stem.upper()+'.WPK')
    with tempfile.TemporaryDirectory() as stage:
        shutil.copyfile(source,Path(stage)/name)
        command = [sys.executable,tool,'--archive',output,'--srcdir',stage,'--home','VOLT']
        if source.suffix.lower()=='.o88':
            command.extend(['--program',name])
            if source.stat().st_size > 64512:
                command.append("--big")
        subprocess.run(command,check=True)
    subprocess.run([sys.executable,tool,'--verify',output],check=True)


if __name__ == '__main__':
    for filename in sys.argv[2:]:
        bundle(Path(sys.argv[1]),Path(filename))
