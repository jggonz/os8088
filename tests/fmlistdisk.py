"""A 360 KB data disk with enough rows to scroll a zoomed CGA Disk window."""

from contextlib import contextmanager
from pathlib import Path
import subprocess
import sys
import tempfile


@contextmanager
def paging_disk():
    with tempfile.TemporaryDirectory(prefix="os88-fm-list-") as temp:
        disk = Path(temp) / "rows.img"
        folders = [arg for row in range(32)
                   for arg in ("--folder", "APPS/ROW%02d" % row)]
        tool = Path(__file__).resolve().parents[1] / "tools" / "os88disk.py"
        subprocess.run([sys.executable, str(tool), "--size", "360",
                        "-o", str(disk), *folders], check=True)
        yield str(disk)
