"""Read x86 COFF archive members, sections and symbols."""

import struct


def archive_members(data):
    if not data.startswith(b"!<arch>\n"):
        return
    offset = 8
    long_names = b""
    while offset + 60 <= len(data):
        header = data[offset:offset + 60]
        if header[58:60] != b"`\n":
            raise ValueError(f"Invalid archive header at {offset:#x}")
        size = int(header[48:58].rstrip(b" \0"))
        name = header[:16].decode("ascii").strip()
        body = data[offset + 60:offset + 60 + size]
        if name == "//":
            long_names = body
        elif name not in ("/", "/SYM64/"):
            if name.startswith("/") and name[1:].isdigit():
                name = long_names[int(name[1:]):].split(b"\0", 1)[0].decode("ascii")
            yield name.rstrip("/"), body
        offset += 60 + size + size % 2


def coff_sections(data):
    if len(data) < 20:
        return
    machine, count, _, symbols_at, symbol_count, optional_size, _ = struct.unpack_from("<HHIIIHH", data)
    if machine != 0x14c or 20 + optional_size + count * 40 > len(data):
        return
    sections = []
    for index in range(count):
        header = 20 + optional_size + index * 40
        name = data[header:header + 8].rstrip(b"\0").decode("ascii")
        size, raw = struct.unpack_from("<II", data, header + 16)
        flags = struct.unpack_from("<I", data, header + 36)[0]
        sections.append((name, data[raw:raw + size], flags, {}))
    strings_at = symbols_at + symbol_count * 18
    index = 0
    while symbols_at and index < symbol_count:
        offset = symbols_at + index * 18
        name_bytes = data[offset:offset + 8]
        if name_bytes[:4] == b"\0" * 4:
            start = strings_at + struct.unpack_from("<I", name_bytes, 4)[0]
            name_bytes = data[start:].split(b"\0", 1)[0]
        name = name_bytes.rstrip(b"\0").decode("ascii", errors="replace")
        value, section, _, storage, auxiliaries = struct.unpack_from("<IhHBB", data, offset + 8)
        if 0 < section <= count and storage in (2, 3) and not name.startswith("."):
            sections[section - 1][3].setdefault(value, []).append(name)
        index += 1 + auxiliaries
    yield from sections
