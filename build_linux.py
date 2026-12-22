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
    package = Path(tmp) / "lynkauto"
    package.mkdir()
    for name in ("__init__.py", "core.py", "schedule.py"):
        copyfile(root / "lynkauto" / name, package / name)
    services = package / "services"
    services.mkdir()
    for source in (root / "lynkauto" / "services").glob("*.py"):
        copyfile(source, services / source.name)
    create_archive(tmp, out, interpreter="/usr/bin/env python3", compressed=True)
print(out)
