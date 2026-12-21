"""Build a portable Python 3 command-line archive without desktop dependencies."""
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipapp import create_archive

root = Path(__file__).resolve().parent
out = root / "_build" / "dist" / "LynkAuto.pyz"
out.parent.mkdir(parents=True, exist_ok=True)
with TemporaryDirectory() as tmp:
    copyfile(root / "app_main.py", Path(tmp) / "__main__.py")
    for name in ("lynk_auto.py", "lynk_schedule.py"):
        copyfile(root / name, Path(tmp) / name)
    create_archive(tmp, out, interpreter="/usr/bin/env python3", compressed=True)
print(out)
