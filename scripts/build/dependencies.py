"""Emit NMAKE rules for transitive project includes from the module build directory."""
from functools import cache
from pathlib import Path
import os
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
SDK = ROOT / "include"
INCLUDE = re.compile(r'^\s*#\s*include\s*(?:"([^"]+)"|<(fs6/[^>]+)>)', re.M)


@cache
def includes(path):
    result = []
    for local, public in INCLUDE.findall(path.read_text(encoding="utf-8")):
        if public:
            header = SDK / public
        else:
            header = path.parent / local
            if not header.is_file():
                header = source / local
        if not header.is_file():
            raise FileNotFoundError(f"{path}: missing {local or public}")
        result.append(header.resolve())
    return result


def dependencies(unit):
    pending, visited = [unit], set()
    while pending:
        path = pending.pop()
        if path not in visited:
            visited.add(path)
            pending.extend(includes(path))
    return sorted(os.path.relpath(path) for path in visited)


if __name__ == "__main__":
    target = sys.argv[1]
    makefile = ROOT / "scripts/build" / (target + ".mak")
    manifest = makefile.read_text()
    source = Path(re.search(r"^SOURCE=(.+)$", manifest, re.M)[1]).resolve()
    # Only indented entries in the object list, never generated .obj targets.
    objects = re.findall(r"^[ \t]+(\w+)\.obj\b", manifest, re.M)
    units = {}
    for path in source.rglob("*"):
        if path.suffix in (".c", ".cpp") and path.stem in objects:
            if path.stem in units:
                raise ValueError(f"Duplicate object name: {path} and {units[path.stem]}")
            units[path.stem] = path

    rules = []
    for name in objects:
        if name not in units:
            raise FileNotFoundError(f"{makefile.name}: no source for {name}.obj below {source}")
        deps = dependencies(units[name])
        deps.extend("$(BUILD)\\" + filename for filename in
                    (makefile.name, "common.mak", "environment.cmd", "dependencies.py"))
        rules.append(f"{name}.obj: " + " \\\n    ".join(deps))
        rules.append(f"\tcl $(CFLAGS) /Fo$@ {os.path.relpath(units[name])}")
    Path("dependencies.mak").write_text("\n".join(rules) + "\n")
