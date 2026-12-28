"""Compare raw function spans using reccmp address pairs and rebuilt PDB sizes."""
import argparse
import json
import re
import struct
from pathlib import Path

from reccmp.cvdump import Cvdump
from reccmp.formats import detect_image
from reccmp.formats.pe import PEDataDirectoryItemType
from reccmp.types import EntityType


def code_layout(image):
    """Include both code contributions and symbol addresses in the VC5 map."""
    lines = image.with_suffix(".map").read_text(errors="replace").splitlines()
    sections = {line.split(":")[0].strip() for line in lines
                if line.rstrip().endswith(" CODE") and ":" in line}
    if not sections:
        raise ValueError(f"No code sections in the map for {image}")
    return sorted(line.split() for line in lines
                  if line.split(":")[0].strip() in sections)


def import_names(image):
    """Read PE32 hint/name records through the lookup table, even for bound IATs."""
    records = {}
    for lookup, dll_addr, iat in image.get_import_descriptors():
        module = image.read_string(dll_addr).lower()
        if lookup == image.imagebase:
            lookup = iat
        while True:
            rva, = struct.unpack("<I", image.read(lookup, 4))
            if not rva:
                break
            lookup += 4
            if rva & 0x80000000:
                continue
            addr = image.imagebase + rva
            hint, = struct.unpack("<H", image.read(addr, 2))
            records[module, image.read_string(addr + 2)] = hint, rva
    return records


def compare_imports(original, rebuilt):
    def slots(image):
        return {entry.addr: (entry.module.lower(), entry.name, entry.ordinal)
                for entry in image.imports}

    left, right = slots(original), slots(rebuilt)
    same = sum(right.get(addr) == target for addr, target in left.items())
    print(f"Identical import slots {same}/{len(left)}  "
          f"additional slots {len(right.keys() - left.keys())}")
    names = import_names(original)
    other = import_names(rebuilt)
    common = names.keys() & other.keys()
    hints = sum(names[key][0] == other[key][0] for key in common)
    addresses = sum(names[key][1] == other[key][1] for key in common)
    print(f"Identical import hints {hints}/{len(names)}  "
          f"same hint/name RVA {addresses}/{len(names)}  "
          f"missing names {len(names) - len(common)}  additional names {len(other) - len(common)}")


def resources(image):
    """Index PE payloads by type, name and language, independent of layout."""
    directory = image.get_data_directory_region(PEDataDirectoryItemType.RESOURCE_TABLE)
    if directory is None:
        return {}
    data = image.read(directory.virtual_address, directory.virtual_size)
    entries = {}
    flag = 1 << 31

    def visit(offset, path):
        named, numeric = struct.unpack_from("<HH", data, offset + 12)
        for i in range(named + numeric):
            key, target = struct.unpack_from("<II", data, offset + 16 + i * 8)
            if key & flag:
                pos = key ^ flag
                length, = struct.unpack_from("<H", data, pos)
                key = data[pos + 2:pos + 2 + length * 2].decode("utf-16le")
            label = (*path, key)
            if target & flag and len(label) < 3:
                visit(target ^ flag, label)
            elif target & flag or len(label) != 3 or label in entries:
                raise ValueError(f"Invalid PE resource path {label}")
            else:
                rva, size, codepage = struct.unpack_from("<III", data, target)
                payload = image.read(image.imagebase + rva, size)
                if len(payload) != size:
                    raise ValueError(f"Incomplete resource {label}")
                entries[label] = payload, rva, codepage

    visit(0, ())
    return entries


def compare_resources(original, rebuilt):
    left, right = resources(original), resources(rebuilt)
    common = left.keys() & right.keys()
    payloads, addresses, pages = (
        sum(left[key][i] == right[key][i] for key in common) for i in range(3)
    )
    print(f"Identical resource payloads {payloads}/{len(left)}  "
          f"same RVA {addresses}/{len(left)}  same code page {pages}/{len(left)}  "
          f"missing {len(left) - len(common)}  additional {len(right) - len(common)}")


def compare_entry_ranges(original, rebuilt, rows):
    """Partition aligned .text at report entries, including gaps and padding."""
    left = original.get_section_by_name(".text")
    right = rebuilt.get_section_by_name(".text")
    if (left.virtual_address, left.virtual_size) != (right.virtual_address, right.virtual_size):
        raise ValueError("Entry ranges require equal .text addresses and virtual sizes")
    start = left.virtual_address
    end = start + left.virtual_size
    entries = {}
    for row in rows:
        if row["type"] != EntityType.FUNCTION.value:
            continue
        addr = int(row["address"], 16)
        if not start <= addr < end:
            continue
        if not row.get("recomp") or int(row["recomp"], 16) != addr:
            raise ValueError(f"Unaligned .text entry at {addr:#x}")
        entries.setdefault(addr, []).append(row["name"])
    if not entries:
        raise ValueError("No function entries in .text")
    entries.setdefault(start, ["<before first entry>"])
    bounds = sorted(entries) + [end]
    changed = differences = 0
    for addr, limit in zip(bounds, bounds[1:]):
        size = limit - addr
        a = original.read(addr, size)
        b = rebuilt.read(addr, size)
        if len(a) != size or len(b) != size:
            raise ValueError(f"Incomplete entry range at {addr:#x}")
        if a != b:
            count = sum(x != y for x, y in zip(a, b))
            changed += 1
            differences += count
            print(f"[{addr:#010x}, {limit:#010x})  differing bytes {count:5}/{size:<5} "
                  f"{', '.join(entries[addr])}")
    print(f"Identical .text ranges {len(entries) - changed}/{len(entries)}  "
          f"identical bytes {left.virtual_size - differences}/{left.virtual_size}")


def compare_range(original, rebuilt, start, end):
    size = end - start
    left = original.read(start, size)
    right = rebuilt.read(start, size)
    if len(left) != size or len(right) != size:
        raise ValueError(f"Incomplete image range {start:#x}..{end:#x}")
    equal = sum(a == b for a, b in zip(left, right))
    print(f"[{start:#010x}, {end:#010x})  identical bytes {equal}/{size}")


def compare_globals(source, map_file, module):
    """Compare annotated g_ definitions with public C and C++ map symbols."""
    marker = re.compile(
        rf"//\s*GLOBAL:\s+{re.escape(module)}\s+(0x[0-9a-fA-F]+)\s+"
        r"[^;\n]*?\b(g_\w+)\b"
    )
    expected = {}
    for path in source.rglob("*"):
        if path.suffix.lower() not in (".c", ".cpp"):
            continue
        for address, name in marker.findall(path.read_text(encoding="utf-8")):
            if name in expected:
                raise ValueError(f"{path}: duplicate global {name}")
            expected[name] = int(address, 16)
    if not expected:
        raise ValueError(f"No annotated g_ definitions for {module} in {source}")

    symbol = re.compile(r"^\s*[\da-fA-F]+:[\da-fA-F]+\s+[_?](g_\w+)(?:@@\S+)?\s+([\da-fA-F]+)\s")
    actual = {}
    for line in map_file.read_text(errors="replace").splitlines():
        match = symbol.match(line)
        if match and match[1] in expected:
            actual[match[1]] = int(match[2], 16)
    same = sum(expected[name] == addr for name, addr in actual.items())
    print(f"Same global VA {same}/{len(actual)}  absent from map {len(expected) - len(actual)}")
    for name, addr in sorted(expected.items(), key=lambda item: item[1]):
        if actual.get(name) != addr:
            dest = f"{actual[name]:#010x}" if name in actual else "   missing"
            print(f"{addr:#010x} {dest} {name}")


def compare_file(original, rebuilt, sections):
    """Compare physical offsets, counting any unmatched tail in the total."""
    left, right = original.read_bytes(), rebuilt.read_bytes()
    size = max(len(left), len(right))
    identical = sum(a == b for a, b in zip(left, right))
    print(f"Identical file bytes {identical}/{size}  original {len(left)}  rebuilt {len(right)}")
    for section in sections:
        start, end = section.physical_range.start, section.physical_range.stop
        if end > len(left):
            raise ValueError(f"Truncated original section {section.name}")
        if start < end:
            same = sum(a == b for a, b in zip(left[start:end], right[start:end]))
            print(f"File [{start:#010x}, {end:#010x})  identical bytes {same}/{end-start}  {section.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("rebuilt", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--symbols-from", type=Path, metavar="IMAGE",
                        help="Use a companion PDB after checking both VC5 code maps")
    parser.add_argument("--list", action="store_true", help="List identical spans")
    parser.add_argument("--differences", action="store_true",
                        help="List differing spans with byte counts and first mismatch offsets")
    parser.add_argument("--globals", type=Path, metavar="SOURCE",
                        help="Check annotated g_ variables against the VC5 map")
    parser.add_argument("--imports", action="store_true",
                        help="Check import slots, hints and hint/name RVAs")
    parser.add_argument("--file", action="store_true",
                        help="Compare the complete files and original section ranges at disk offsets")
    parser.add_argument("--entry-ranges", action="store_true",
                        help="Show differing .text ranges between aligned entries, including padding")
    parser.add_argument("--resources", action="store_true",
                        help="Check PE resources by type, name and language")
    parser.add_argument("--range", nargs=2, action="append", default=[],
                        type=lambda s: int(s, 0), metavar=("START", "END"),
                        help="Compare bytes at the same VAs, excluding END")
    args = parser.parse_args()
    report = json.loads(args.report.read_bytes())
    if not all(path.name.lower() == report["file"].lower()
               for path in (args.original, args.rebuilt)):
        parser.error("Both image names must match the report")

    original = detect_image(args.original)
    rebuilt = detect_image(args.rebuilt)
    symbol_image = args.symbols_from or args.rebuilt
    if args.symbols_from:
        if code_layout(symbol_image) != code_layout(args.rebuilt):
            parser.error("Code maps differ, cannot reuse function sizes or report addresses")
        print(f"Identical VC5 code maps. Using reccmp scores and PDB sizes from {symbol_image}")
    symbols = Cvdump(symbol_image.with_suffix(".pdb")).symbols().run().symbols
    sizes = {rebuilt.get_abs_addr(s.section, s.offset): s.size
             for s in symbols if s.size > 0}
    total = compared = identical = perfect = aligned = 0
    for row in report["data"]:
        if row["type"] != EntityType.FUNCTION.value:
            continue
        total += 1
        perfect += row["matching"] == 1
        if not row.get("recomp"):
            continue
        start = int(row["address"], 16)
        dest = int(row["recomp"], 16)
        aligned += start == dest
        size = sizes.get(dest)
        if size is None:
            continue
        compared += 1
        left = original.read(start, size)
        right = rebuilt.read(dest, size)
        if len(left) != size or len(right) != size:
            raise ValueError(f"Incomplete function span at {start:#x} / {dest:#x}")
        if left == right:
            identical += 1
            if args.list:
                print(f"{start:#010x} {dest:#010x} {size:5} {row['name']}")
        elif args.differences:
            offsets = [offset for offset, (a, b) in enumerate(zip(left, right)) if a != b]
            print(f"{start:#010x} {dest:#010x} {len(offsets):5}/{size:<5} "
                  f"first +{offsets[0]:#x}  {row['name']}")

    print(f"{report['file']}  reccmp 100% {perfect}/{total}  "
          f"raw identical {identical}/{compared}  unmeasured {total - compared}  "
          f"same entry VA {aligned}/{total}")
    if args.file:
        compare_file(args.original, args.rebuilt, original.sections)
    if args.entry_ranges:
        compare_entry_ranges(original, rebuilt, report["data"])
    if args.imports:
        compare_imports(original, rebuilt)
    if args.resources:
        compare_resources(original, rebuilt)
    if args.globals:
        compare_globals(args.globals, args.rebuilt.with_suffix(".map"), args.report.stem)
    for start, end in args.range:
        if end <= start:
            parser.error("END must be greater than START")
        compare_range(original, rebuilt, start, end)


if __name__ == "__main__":
    main()
