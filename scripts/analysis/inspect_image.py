"""Inspect an x86 image VA range using the project's pinned reccmp dependencies."""

import argparse
import struct

from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from reccmp.formats import detect_image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image")
    parser.add_argument("start", type=lambda value: int(value, 0))
    parser.add_argument("end", type=lambda value: int(value, 0))
    parser.add_argument("--data", action="store_true", help="Show bytes and DWORDs instead of code")
    args = parser.parse_args()
    if args.end <= args.start:
        parser.error("end must be greater than start")
    image = detect_image(args.image)
    data = image.read(args.start, args.end - args.start)
    if args.data:
        for offset in range(0, len(data), 16):
            row = data[offset:offset + 16]
            words = " ".join(f"{word[0]:08x}" for word in struct.iter_unpack("<I", row[:len(row) // 4 * 4]))
            print(f"{args.start + offset:08x}: {row.hex(' '):47}  {words}")
        return
    imports = {f"dword ptr [{entry.addr:#x}]": entry for entry in image.imports}
    for instruction in Cs(CS_ARCH_X86, CS_MODE_32).disasm(data, args.start):
        entry = imports.get(instruction.op_str)
        suffix = f" ; {entry.module}!{entry.name or '#' + str(entry.ordinal)}" if entry else ""
        print(f"{instruction.address:08x}: {instruction.mnemonic:8} {instruction.op_str}{suffix}")


if __name__ == "__main__":
    main()
