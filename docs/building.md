# Build and comparison

Follow the [toolchain setup](toolchain.md#local-setup) first. Run commands from
the repository root in PowerShell.

| Command | Effect |
| --- | --- |
| `.\build.cmd` | Incrementally build all targets |
| `.\build.cmd SIM1` | Build one target |
| `.\build.cmd clean` | Remove the contents of `build/` |
| `.\build.cmd rebuild` | Clean and build all targets |
| `.\report.cmd` | Compare all targets and write the overview |
| `.\report.cmd SIM1` | Compare one target and update the overview |

Each module builds in `build/<target>/` with the VC5 NMAKE. The dependency
scanner follows project includes and generates `dependencies.mak` there.
Makefile and environment changes invalidate the module's objects. Use rebuild
after replacing the toolchain. Compiler and linker options are uniform within
each module. Do not introduce flags for single translation units.

## Reports

Reports are written to `reports/`, separate from the build output, so cleaning
the build keeps them.

| File | Contents |
| --- | --- |
| `index.html`, `OVERVIEW.md` | Summary of all targets |
| `<target>.html` | Searchable function list with assembly differences |
| `<target>.json` | Scores and differences for scripts |
| `<target>.svg`, `<target>.log` | Progress graphic and reccmp output |

The script writes the local image paths to `reccmp-user.yml` and
`build/reccmp-build.yml` on every run. Scores cover the functions that reccmp
pairs with a rebuilt function. They do not measure the share of the binary that
has been reconstructed.

To print the difference of a single function:

```powershell
cd build
..\.venv\Scripts\reccmp-reccmp.exe --target FLTSIM98 --verbose 0x00401080
```

## Comparing single units

`scripts/comparison/match_object.py` compiles individual source files with the
module's options in a temporary directory and compares every annotated function
with the retail image. It needs no link, so it works while a module is incomplete.

```powershell
.venv\Scripts\python.exe scripts/comparison/match_object.py SIM1 src/sim/SIM1/module/entry.cpp --diff
```

MATCH means equal instructions and consistent operands, OPERANDS equal
instructions with at least one contradictory operand, and DIFF different
instructions. The reccmp report remains the reference for scores.

## Comparing bytes

After generating the reports, `compare_bytes.py` checks literal bytes including
absolute operands and relative call displacements. Run it with `--help` for the
import, resource, section and range checks.

```powershell
.venv\Scripts\python.exe scripts/comparison/compare_bytes.py "original/Flight Simulator/SIM/SIM1.sim" build/SIM1/SIM1.sim reports/SIM1.json
```

These counts stay low until the functions of a module are at their original addresses.
