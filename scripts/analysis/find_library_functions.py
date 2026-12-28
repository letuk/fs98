"""Look for x86 function bodies and named code symbols in COFF libraries."""

import argparse
import json
from pathlib import Path
import re

from capstone import Cs, CS_ARCH_X86, CS_MODE_32, CS_OP_MEM, CS_OP_IMM
from reccmp.formats import detect_image


if __package__:
    from .coff import archive_members, coff_sections
else:
    from coff import archive_members, coff_sections


def code_sections(data):
    for name, body, flags, symbols in coff_sections(data):
        if flags & 0x20000000:
            yield name, body, symbols


def function_pattern(image, start, end):
    decoder = Cs(CS_ARCH_X86, CS_MODE_32)
    decoder.detail = True
    instructions = list(decoder.disasm(image.read(start, end - start), start))
    while instructions and instructions[-1].mnemonic in ("nop", "int3"):
        instructions.pop()
    if not instructions:
        raise ValueError(f"No instructions at {start:#x}")
    size = instructions[-1].address + instructions[-1].size - start
    original = image.read(start, size)
    masked = set()
    for address in image.relocations:
        if start <= address and address + 4 <= start + size:
            masked.update(range(address - start, address - start + 4))
    for instruction in instructions:
        address_immediate = any(operand.type == CS_OP_IMM and image.is_valid_vaddr(operand.imm)
                                for operand in instruction.operands)
        if instruction.imm_size == 4 and (instruction.mnemonic in ("call", "jmp") or address_immediate):
            masked.update(range(instruction.address - start + instruction.imm_offset,
                                instruction.address - start + instruction.imm_offset + 4))
        if instruction.disp_size == 4 and any(
            operand.type == CS_OP_MEM and operand.mem.base == 0
            for operand in instruction.operands
        ):
            masked.update(range(instruction.address - start + instruction.disp_offset,
                                instruction.address - start + instruction.disp_offset + 4))
    expression = b"".join(b"." if index in masked else re.escape(bytes([value]))
                          for index, value in enumerate(original))
    return re.compile(expression, re.DOTALL), size, len(masked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image")
    parser.add_argument("libraries", nargs="+", type=Path)
    parser.add_argument("--function", action="append", default=[], metavar="START:END")
    parser.add_argument("--symbol", action="append", default=[])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    image = detect_image(args.image)
    functions = {}
    for value in args.function:
        start, end = (int(part, 0) for part in value.split(":"))
        pattern, size, masked = function_pattern(image, start, end)
        functions[start] = {"size": size, "masked_bytes": masked, "pattern": pattern, "matches": []}
    paths = sorted({path for root in args.libraries for path in
                    ([root] if root.is_file() else root.rglob("*.LIB"))})
    named_symbols = []
    section_count = 0
    for path in paths:
        for member, data in archive_members(path.read_bytes()):
            for section, body, symbols in code_sections(data):
                section_count += 1
                for offset, names in symbols.items():
                    for name in names:
                        if name in args.symbol:
                            named_symbols.append({"library": str(path), "member": member,
                                                  "section": section, "offset": offset, "symbol": name})
                for details in functions.values():
                    for match in details["pattern"].finditer(body):
                        # Only accept a defined code symbol at the exact entry.
                        if match.start() in symbols:
                            details["matches"].append({"library": str(path), "member": member,
                                                       "section": section, "offset": match.start(),
                                                       "symbols": symbols[match.start()]})
    output = {"libraries": [str(path) for path in paths], "code_sections": section_count,
              "functions": {f"{address:#x}": {key: value for key, value in details.items() if key != "pattern"}
                            for address, details in functions.items()}, "named_symbols": named_symbols}
    args.output.write_text(json.dumps(output, indent=2) + "\n")
    print(f"Scanned {len(paths)} libraries, {section_count} executable COFF sections.")
    for address, details in functions.items():
        print(f"{address:#010x}: {details['size']} bytes, {len(details['matches'])} code-entry matches")
    print(f"Found {len(named_symbols)} requested named symbols. Details: {args.output}")


if __name__ == "__main__":
    main()
