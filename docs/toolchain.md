# Toolchain

The simulator binaries report PE linker version 5.0 and import `MSVCRT.dll`. The
host and the dialog modules also import `MFC42.DLL`. The working toolchain is
Visual C++ 5.0 without a service pack: compiler `11.00.7022` and linker
`5.00.7022`. The exact original compiler and service pack revision remain unverified.

| Evidence | Address |
| --- | --- |
| The rebuilt functions of the application class match, including the generated destructors | `FLTSIM98.EXE` 0x00401040–0x004010a5 |
| The CRT startup from the VC5 `MSVCRT.LIB` scores 87.22% in reccmp | `FLTSIM98.EXE` 0x00414d80 |
| The module entry points match | `SIM1.sim` 0x22001000, `MAIN.DLL` 0x10001000 |

## Settings

The shared options are `/Gz /O2 /Ob1 /MD /Z7`. They were established for the
[Combat Flight Simulator reconstruction](https://github.com/letuk/cfs/blob/main/docs/toolchain.md)
and serve as a starting point here. That document also covers techniques for later
stages, such as function order, import order and resources.

- `/Gz` makes stdcall the default. Do not repeat the keyword in declarations.
- FLTSIM98 adds `/GX /DSTRICT /D_AFXDLL` for exception cleanup, typed handles and
  shared MFC. It links the CRT before MFC, because the retail deleting destructor
  at 0x00401080 calls `operator delete` from MSVCRT. With MFC first, the call goes
  to MFC42 ordinal 825.
- SIM1 adds `/D_KERNEL32_`, since retail calls `DisableThreadLibraryCalls` through
  a linker thunk at 0x22014160. MAIN calls it through the import table directly.

`/DEBUG` and `/Z7` only serve reccmp, which needs a PDB. The retail files have no
debug directory.

## Local setup

[scripts/setup.ps1](../scripts/setup.ps1) creates `.venv` with the pinned reccmp
release and extracts the compiler, linker, headers and libraries into
`tools/vc5/`. It installs nothing system-wide and skips finished steps. It
requires `uv` and an image of the Visual C++ 5.0 CD.

```powershell
.\scripts\setup.ps1 -VisualCIso <path to VCPP-5.00.iso>
```
