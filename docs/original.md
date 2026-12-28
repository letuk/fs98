# Retail binaries

The reference is a German installation of Flight Simulator 98. The dialog modules
in `English/` and the resource libraries hold German resources despite their names.
The host and MAIN have English resources. All executables are x86 PE32 files. Hashes of the
targets are in [reccmp-project.yml](../reccmp-project.yml).

| Files | Linker | File version | Contents |
| --- | --- | --- | --- |
| `FLTSIM98.EXE` | 5.00 | 6.10.419 | Host application |
| `SIM/SIM1.sim` | 5.00 | 6.10.419 | Flight dynamics |
| `Modules/*.DLL` | 5.00 | 17 × 6.10.419, 10 × 6.10.440 | Simulator modules |
| `English/*.DLL` | 5.00 | 6.10.419 | Dialog modules, MFC |
| `Gauges/*.GAU` | 5.00 | 105 × 6.10.419, 14 × 6.10.440, 1 × 6.10.441 | Panel gauges |
| `SIMSUI.DLL` | 5.00 | 6.10.419 | Shared MFC dialog controls with 540 exports |
| `DIALOG.DLL`, `ENGLISH.FLL` | 5.00 | 6.10.419 | Mostly resources |
| `Help/FSHLP.DLL` | 5.00 | 6.10.418 | Help and splash screen support |
| `FLTSIM95.EXE` | 4.20 | 6.10.406 | Separate small executable, only imports KERNEL32 |
| `Uninstal.exe`, `SetupEnu.dll` | 4.20 | – | Setup |

Most 6.10.419 modules have the link time 1997-08-26 20:01 UTC and a distinct
image base. The 6.10.440 modules, including `MAIN.DLL`, date from 1997-10-17 to
1997-10-20 and use the default base 0x10000000. They appear to come from a later
update. `FLTSIM98.EXE` was linked on 1997-10-29 although its version is 6.10.419.

None of the files has a Rich header or a PDB path.

## Module interface

Modules export the data symbols `ImportTable` and `Linkage`. This was checked in
SIM1, MAIN, PANELS and World:

- `Linkage` starts with six words: module ID, initialization function,
  termination function, two words that are zero in these files, and a dialog
  table pointer that only World sets. Module-specific function pointers follow.
- `ImportTable` holds pairs of module ID and linkage pointer. A zero ID ends it.

GLOBAL exports only `Linkage`.

| Module | ID | `Linkage` |
| --- | ---: | --- |
| Host | 0x01 | 0x00417ba0 in `FLTSIM98.EXE`, not exported |
| GLOBAL | 0x02 | 0x20723000 |
| MAIN | 0x03 | 0x100200c0 |
| PANELS | 0x0f | 0x1000f050 |
| SIM1 | 0x19 | 0x22016058 |

The host table is 800 bytes long, six words followed by 194 function pointers.
Its counterpart in Combat Flight Simulator has 864 bytes. MAIN's initialization
starts with calls through slots +0x18 and +0x298 in both products. The remaining
slots have not been compared.
