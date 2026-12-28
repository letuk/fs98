"""Compile single translation units and compare their functions with the retail image.

No link is required, so incomplete modules and several concurrent sessions can
be checked independently. Every run compiles into its own temporary directory
with the flags from scripts/build/<target>.mak and common.mak.

Address operands are compared symbolically. Each rebuilt symbol must resolve to
one retail address, and that address must agree with the FUNCTION and GLOBAL
annotations in the module. Floating point and string literals are compared by
value. A result of MATCH means equal instructions and consistent operands;
OPERANDS means equal instructions with at least one contradictory operand.
"""

import argparse
import bisect
import difflib
from functools import cache
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from reccmp.formats import detect_image

ROOT = Path(__file__).resolve().parents[2]
VC = ROOT / "tools/vc5/DEVSTUDIO/VC"
DECODER = Cs(CS_ARCH_X86, CS_MODE_32)
DECODER.detail = True
FAKE = 0x60000000  # Rebuilt symbols are placed here, far from any retail image.
SPACING = 0x100000


def make_variable(text, name, default=""):
    match = re.search(rf"^{name}=(.*)$", text, re.M)
    return match[1].strip() if match else default


def compile_unit(target, unit, directory, extra):
    manifest = (ROOT / f"scripts/build/{target}.mak").read_text()
    common = (ROOT / "scripts/build/common.mak").read_text()
    source = make_variable(manifest, "SOURCE").replace("..\\..\\", str(ROOT) + "\\")
    flags = make_variable(common, "CFLAGS")
    flags = flags.replace("$(MODULE_FLAGS)", make_variable(manifest, "MODULE_FLAGS"))
    flags = flags.replace("..\\..\\include", str(ROOT / "include")).replace("$(SOURCE)", source)
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join(map(str, (VC / "BIN", VC.parent / "SHAREDIDE/BIN", VC / "REDIST"))) \
        + os.pathsep + env["PATH"]
    env["INCLUDE"] = f"{VC / 'INCLUDE'};{VC / 'MFC/INCLUDE'}"
    for name in ("CL", "_CL_"):
        env.pop(name, None)
    output = Path(directory) / (unit.stem + ".obj")
    run = subprocess.run([str(VC / "BIN/CL.EXE"), *flags.split(), *extra, f"/Fo{output}", str(unit)],
                         env=env, cwd=directory, capture_output=True, text=True, errors="replace")
    messages = [line for line in (run.stdout + run.stderr).splitlines()
                if line.strip() and line.strip() != unit.name]
    print("\n".join(messages), end="\n" if messages else "")
    if run.returncode:
        sys.exit(run.returncode)
    return output.read_bytes()


class Object:
    """The sections, symbols and relocations of one x86 COFF object."""

    def __init__(self, data):
        _, count, _, symbols_at, symbol_count, optional, _ = struct.unpack_from("<HHIIIHH", data)
        strings = symbols_at + symbol_count * 18
        self.symbols = {}
        index = 0
        while index < symbol_count:
            at = symbols_at + index * 18
            raw = data[at:at + 8]
            if raw[:4] == b"\0" * 4:
                raw = data[strings + struct.unpack_from("<I", raw, 4)[0]:].split(b"\0", 1)[0]
            value, section, kind, storage, auxiliaries = struct.unpack_from("<IhHBB", data, at + 8)
            self.symbols[index] = (raw.rstrip(b"\0").decode("latin1"), value, section, kind, storage)
            index += 1 + auxiliaries
        self.sections = [None]
        for index in range(count):
            at = 20 + optional + index * 40
            name = data[at:at + 8].rstrip(b"\0").decode()
            size, raw, relocations = struct.unpack_from("<III", data, at + 16)
            total = struct.unpack_from("<H", data, at + 32)[0]
            fixups = [struct.unpack_from("<IIH", data, relocations + i * 10) for i in range(total)]
            self.sections.append((name, data[raw:raw + size] if raw else b"", fixups))

    def functions(self):
        """Yield name, code and symbolic fixups for each function."""
        for number, section in enumerate(self.sections):
            if section is None or not section[0].startswith(".text"):
                continue
            name, data, fixups = section
            starts = sorted((value, symbol) for symbol, value, index, kind, _ in self.symbols.values()
                            if index == number and kind == 0x20)
            for i, (start, symbol) in enumerate(starts):
                end = starts[i + 1][0] if i + 1 < len(starts) else len(data)
                yield symbol, number, start, data[start:end], \
                    [(at - start, index, kind) for at, index, kind in fixups if start <= at < end]


@cache
def annotations(target):
    """Map annotated retail addresses to names, using the definition that follows."""
    manifest = (ROOT / f"scripts/build/{target}.mak").read_text()
    source = ROOT / make_variable(manifest, "SOURCE").replace("..\\..\\", "").replace("\\", "/")
    functions, data = {}, {}
    for path in sorted(source.rglob("*")):
        if path.suffix not in (".c", ".cpp", ".h"):
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for number, line in enumerate(lines):
            match = re.match(rf"\s*// (FUNCTION|LIBRARY|GLOBAL|STUB): {target} (0x[0-9a-fA-F]+)", line)
            if not match:
                continue
            following = number + 1
            while following < len(lines) and re.match(r"\s*(//|$)", lines[following]):
                following += 1
            text = " ".join(lines[following:following + 3])
            address = int(match[2], 16)
            if match[1] == "GLOBAL":
                text = re.split(r"=|;|\{", text)[0]
                pointer = re.search(r"\(\s*\w*\s*\*+\s*(\w+)", text)
                name = pointer or re.search(r"(\w+)\s*(?:\[[^\]]*\]\s*)*$", text)
            else:
                name = re.search(r"([\w:~]+)\s*\(", re.sub(r"__declspec\s*\([^)]*\)", "", text))
            if name:
                (data if match[1] == "GLOBAL" else functions)[address] = (name[1], path)
    return functions, data


def plain_name(symbol):
    """Undecorate a symbol. C compilers append $S and a number to static data."""
    if symbol.startswith(("??0", "??1")):
        scopes = symbol[3:].split("@@")[0].split("@")
        return "::".join([*reversed(scopes), ("~" if symbol[2] == "1" else "") + scopes[0]])
    if symbol.startswith("?"):
        parts = symbol[1:].split("@@")[0].split("@")
        return "::".join(reversed([part for part in parts if part]))
    return re.sub(r"(@\d+|\$S\d+)$", "", symbol.lstrip("_"))


def same_name(symbol, name):
    return plain_name(symbol) == name or plain_name(symbol).split("::")[-1] == name.split("::")[-1]


class Listing:
    """Normalized instructions. References keep the raw target for later checks."""

    def __init__(self):
        self.rows, self.text, self.references = [], [], []

    def add(self, row, text, references=()):
        self.rows.append(row)
        self.text.append(text)
        self.references.append(list(references))


def tables_in(code, base, limit):
    """Find jump and index tables that follow the instructions of a function."""
    tables = set()
    for instruction in DECODER.disasm(code, base):
        for value in re.findall(r"0x[0-9a-f]+", instruction.op_str):
            value = int(value, 16)
            scaled = "*4 + " in instruction.op_str or instruction.mnemonic in ("mov", "movzx")
            if scaled and "[" in instruction.op_str and base < value < base + limit:
                tables.add(value)
    return tables


def listing(code, base, external):
    result = Listing()
    tables = sorted(tables_in(code, base, len(code)))
    position = base
    end = base + len(code)
    while position < end:
        if tables and position >= tables[0]:
            stop = next((table for table in tables if table > position), end)
            while position < stop:
                word = code[position - base:position - base + 4]
                value = struct.unpack("<I", word)[0] if len(word) == 4 else None
                if value is not None and base <= value < end:
                    result.add(f".dword +{value - base:#x}", f"{position:08x}: .dword {value:#x}")
                    position += 4
                else:
                    byte = code[position - base]
                    result.add(f".byte {byte:#x}", f"{position:08x}: .byte {byte:#x}")
                    position += 1
            continue
        instruction = next(DECODER.disasm(code[position - base:position - base + 16], position), None)
        if instruction is None:
            result.add(f".byte {code[position - base]:#x}", f"{position:08x}: .byte")
            position += 1
            continue
        references = []
        following = position + instruction.size
        branch = instruction.mnemonic[0] == "j" or instruction.mnemonic.startswith("loop")

        def replace(match):
            value = int(match[0], 16)
            if base <= value < end:
                # Relative, so that one inserted instruction does not affect every later branch.
                if branch and "[" not in instruction.op_str:
                    return f"{value - following:+#x}"
                return f"+{value - base:#x}"
            if external(value):
                references.append(value)
                return "<address>"
            return match[0]

        operands = re.sub(r"0x[0-9a-f]+", replace, instruction.op_str)
        result.add(f"{instruction.mnemonic} {operands}",
                   f"{position:08x}: {instruction.mnemonic} {instruction.op_str}", references)
        position += instruction.size
    while result.rows and result.rows[-1] in ("nop ", "int3 ", "mov edi, edi", ".byte 0x90"):
        for part in (result.rows, result.text, result.references):
            part.pop()
    return result


def retail_extent(image, entry, following):
    """Walk the control flow from an entry to find its last byte."""
    data = image.read(entry, following - entry)
    pending, seen, last = [entry], set(), entry
    while pending:
        position = pending.pop()
        while entry <= position < following and position not in seen:
            seen.add(position)
            instruction = next(DECODER.disasm(data[position - entry:position - entry + 16], position), None)
            if instruction is None:
                break
            last = max(last, position + instruction.size)
            operand = instruction.op_str
            if instruction.mnemonic[0] == "j" or instruction.mnemonic.startswith("loop"):
                if operand.startswith("0x"):
                    pending.append(int(operand, 16))
                elif table := re.search(r"\*4 \+ (0x[0-9a-f]+)", operand):
                    at = int(table[1], 16)
                    while entry <= at <= following - 4:
                        value = struct.unpack_from("<I", data, at - entry)[0]
                        if not entry <= value < following:
                            break
                        pending.append(value)
                        at += 4
                        last = max(last, at)
                if instruction.mnemonic == "jmp":
                    break
            if instruction.mnemonic in ("ret", "retf"):
                break
            position += instruction.size
    # Byte index tables follow the jump table without a branch of their own.
    tables = tables_in(data[:last - entry], entry, following - entry)
    if tables and max(tables) >= last:
        tail = data[:following - entry].rstrip(b"\x90\xcc")
        last = max(last, entry + len(tail))
    return data[:last - entry]


def literal(obj, index):
    """Return the initialized bytes of a compiler-generated constant."""
    name, value, section, _, _ = obj.symbols[index]
    if section <= 0 or not re.match(r"__real@|\?\?_C@|\$SG|\$T", name):
        return None
    _, data, fixups = obj.sections[section]
    if fixups:
        return None
    later = [v for _, v, s, _, _ in obj.symbols.values() if s == section and v > value]
    data = data[value:min(later, default=len(data))]
    if name.startswith("$SG") or name.startswith("??_C@"):
        data = data.split(b"\0", 1)[0] + b"\0"
    return data


def compare(image, target, obj, function, entry, following, module):
    symbol, _, start, code, fixups = function
    functions, data = annotations(target)
    code = bytearray(code)
    names = {}
    base = 0x50000000
    for at, index, kind in fixups:
        name, value, section, _, _ = obj.symbols[index]
        addend, = struct.unpack_from("<i", code, at)
        own = section > 0 and section == function[1] and start <= value + (addend if kind == 6 else 0) < start + len(code)
        if own:
            target_address = base + value - start + addend
        else:
            slot = names.setdefault(index, FAKE + SPACING * len(names) + SPACING // 2)
            target_address = slot + addend
        if kind == 0x14:
            target_address -= base + at + 4
        struct.pack_into("<I", code, at, target_address & 0xffffffff)
    symbols = {slot: index for index, slot in names.items()}

    rebuilt = listing(bytes(code), base, lambda value: value >= FAKE and value < FAKE + SPACING * (len(names) + 1))
    first, last = module
    retail = listing(retail_extent(image, entry, following), entry, lambda value: first <= value < last)
    matcher = difflib.SequenceMatcher(None, retail.rows, rebuilt.rows, autojunk=False)
    errors, resolved = [], {}

    def describe(value):
        slot = FAKE + (value - FAKE) // SPACING * SPACING + SPACING // 2
        return symbols[slot], value - slot

    def symbolic(match):
        try:
            index, addend = describe(int(match[0], 16))
        except KeyError:
            return match[0]  # An ordinary constant such as 0x66666667.
        return plain_name(obj.symbols[index][0]) + (f"{addend:+#x}" if addend else "")

    for tag, left, left_end, right, _ in matcher.get_opcodes():
        if tag != "equal":
            continue
        for offset in range(left_end - left):
            for old, new in zip(retail.references[left + offset], rebuilt.references[right + offset]):
                index, addend = describe(new)
                name = obj.symbols[index][0]
                bytes_expected = literal(obj, index)
                if bytes_expected is not None:
                    if image.read(old - addend, len(bytes_expected)) != bytes_expected:
                        errors.append(f"{old:#x}: literal differs from {name}")
                    continue
                address = old - addend
                previous = resolved.setdefault(name, address)
                if previous != address:
                    errors.append(f"{retail.text[left + offset]}: {plain_name(name)} is both {previous:#x} and {address:#x}")
                known = functions.get(address) or data.get(address)
                if known and not same_name(name.replace("__imp_", ""), known[0]):
                    errors.append(f"{retail.text[left + offset]}: retail {known[0]}, rebuilt {plain_name(name)}")
                elif not known:
                    places = [a for table in (functions, data) for a, (n, _) in table.items()
                              if same_name(name, n)]
                    if places and address not in places:
                        errors.append(f"{retail.text[left + offset]}: {plain_name(name)} is annotated at {places[0]:#x}")
    if retail.rows == rebuilt.rows:
        status = "OPERANDS" if errors else "MATCH"
    else:
        status = "DIFF"
    return status, matcher.ratio(), retail, rebuilt, matcher, sorted(set(errors)), \
        lambda text: re.sub(r"0x6[0-9a-f]{7}", symbolic, text), resolved


def compare_data(image, target, obj, unit):
    """Check initialized data behind GLOBAL annotations, skipping relocated words."""
    functions, data = annotations(target)
    for address, (name, path) in sorted(data.items()):
        if path.resolve() != unit:
            continue
        found = [(value, section) for symbol, value, section, _, storage in obj.symbols.values()
                 if section > 0 and storage in (2, 3) and same_name(symbol, name)]
        if not found:
            continue
        value, section = found[0]
        _, content, fixups = obj.sections[section]
        ends = [v for _, v, s, _, _ in obj.symbols.values() if s == section and v > value]
        content = content[value:min(ends, default=len(content))]
        if not content:
            continue
        expected = image.read(address, len(content))
        pointers = {at - value: index for at, index, _ in fixups if value <= at < value + len(content)}
        for at, index in pointers.items():
            retail, = struct.unpack_from("<I", expected, at)
            addend, = struct.unpack_from("<i", content, at)
            constant = literal(obj, index)
            symbol = obj.symbols[index][0]
            known = functions.get(retail - addend) or data.get(retail - addend)
            if constant is not None:
                if image.read(retail, len(constant)) != constant:
                    print(f"    data {name}+{at:#x}: literal differs from {symbol}")
            elif known and not same_name(symbol, known[0]):
                print(f"    data {name}+{at:#x}: retail {known[0]}, rebuilt {plain_name(symbol)}")
        masked = {at + i for at in pointers for i in range(4)}
        wrong = [i for i in range(len(content)) if i not in masked and content[i] != expected[i]]
        # Alignment padding before the next symbol belongs to neither definition.
        while wrong and len(content) - wrong[-1] <= 3 and content[wrong[-1]] == 0:
            wrong.pop()
        print(f"{address:#x} DATA      {'equal' if not wrong else f'differs at +{wrong[0]:#x}'} {name} ({len(content)} bytes)")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", help="Module name of scripts/build/<target>.mak")
    parser.add_argument("units", nargs="+", type=Path)
    parser.add_argument("--function", action="append", type=lambda value: int(value, 0), default=[],
                        help="Only compare this retail entry; repeatable")
    parser.add_argument("--diff", action="store_true", help="Print differing instructions with context")
    parser.add_argument("--full", action="store_true", help="Print both complete listings")
    parser.add_argument("--symbols", action="store_true",
                        help="Print retail addresses inferred for rebuilt symbols")
    parser.add_argument("--data", action="store_true", help="Also check initialized GLOBAL definitions")
    parser.add_argument("--entries", type=Path,
                        help="Retail entry addresses, one per line (default analysis/<target>.entries)")
    parser.add_argument("--flag", action="append", default=[], help="Additional compiler option for experiments")
    args = parser.parse_args()

    filename = re.search(rf"^  {args.target}:\s*\n\s+filename: (.+)$",
                         (ROOT / "reccmp-project.yml").read_text(), re.M)[1].strip()
    image = detect_image(next((ROOT / "original").rglob(filename)))
    sections = [section for section in image.sections]
    module = (image.imagebase + 0x1000, max(s.virtual_address + s.virtual_size for s in sections))
    text_end = next(s.virtual_address + s.virtual_size for s in sections)
    entries_file = args.entries or ROOT / f"analysis/{args.target}.entries"
    entries = set(annotations(args.target)[0])
    if entries_file.is_file():
        entries.update(int(line.split()[0], 16) for line in entries_file.read_text().splitlines() if line.strip())
    entries = sorted(entries)

    total = matched = 0
    for unit in args.units:
        unit = unit.resolve()
        with tempfile.TemporaryDirectory(prefix="match_") as directory:
            obj = Object(compile_unit(args.target, unit, directory, args.flag))
        compiled = list(obj.functions())
        wanted = {address: name for address, (name, path) in annotations(args.target)[0].items()
                  if path.resolve() == unit}
        for entry, name in sorted(wanted.items()):
            if args.function and entry not in args.function:
                continue
            total += 1
            candidates = [f for f in compiled if plain_name(f[0]) == name] or \
                [f for f in compiled if same_name(f[0], name)]
            if not candidates:
                print(f"{entry:#x} MISSING   {name}: no such function in the object")
                continue
            index = bisect.bisect_right(entries, entry)
            following = entries[index] if index < len(entries) else text_end
            status, ratio, retail, rebuilt, matcher, errors, names, resolved = compare(
                image, args.target, obj, candidates[0], entry, following, module)
            matched += status == "MATCH"
            print(f"{entry:#x} {status:9} {ratio * 100:6.2f}% {name}")
            shown = errors if args.diff or args.symbols or status == "OPERANDS" else errors[:3]
            for error in shown:
                print(f"    {error}")
            if len(shown) < len(errors):
                print(f"    {len(errors) - len(shown)} more operand differences, use --diff")
            if args.symbols:
                for symbol, address in sorted(resolved.items(), key=lambda item: item[1]):
                    print(f"    {address:#x} {symbol}")
            if args.full:
                print("--- retail"), print("\n".join(retail.text))
                print("--- rebuilt"), print("\n".join(map(names, rebuilt.text)))
            elif args.diff and status == "DIFF":
                for group in matcher.get_grouped_opcodes(3):
                    print("    @@")
                    for tag, a, b, c, d in group:
                        if tag == "equal":
                            for old, new in zip(retail.text[a:b], rebuilt.text[c:d]):
                                print(f"      {old:60} | {names(new).split(': ', 1)[1]}")
                        else:
                            for line in retail.text[a:b]:
                                print(f"    - {line}")
                            for line in rebuilt.text[c:d]:
                                print(f"    + {names(line)}")
        if args.data:
            compare_data(image, args.target, obj, unit)
    print(f"{matched}/{total} functions match")


if __name__ == "__main__":
    main()
