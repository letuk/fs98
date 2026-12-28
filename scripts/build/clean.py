"""Remove the contents of build/. Links inside are removed without following them."""
from pathlib import Path
import shutil
import sys

BUILD = Path(__file__).resolve().parents[2] / "build"

if BUILD.is_symlink() or BUILD.is_junction():
    sys.exit("Refusing to clean a build directory that is a link.")
if BUILD.is_dir():
    for entry in BUILD.iterdir():
        if entry.is_dir() and not entry.is_symlink() and not entry.is_junction():
            shutil.rmtree(entry)
        else:
            entry.unlink()
