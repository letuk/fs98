# Project layout

Each retail binary owns one source tree, a makefile, an output directory
and a reccmp target. Source groups follow subsystem ownership. The file
and directory names are reconstructions unless supported by build evidence.

| Path | Contents |
| --- | --- |
| [src/FLTSIM98](../src/FLTSIM98) | Host application |
| [src/sim/SIM1](../src/sim/SIM1) | Simulation module |
| [src/modules/MAIN](../src/modules/MAIN) | Command and settings module |
| [scripts/build](../scripts/build) | VC5 environment, module makefiles and dependency scanning |
| [scripts/analysis](../scripts/analysis) | Ghidra export, PE inspection and library identification |
| [scripts/comparison](../scripts/comparison) | Byte comparison and single-unit matching |
| [scripts/setup.ps1](../scripts/setup.ps1), [scripts/report.py](../scripts/report.py) | Local setup and reports |

These directories are local and ignored by Git:

| Path | Contents |
| --- | --- |
| `original/` | Retail installation |
| `tools/`, `.venv/` | Extracted compiler and Python environment |
| `build/` | Objects, images, PDBs and maps, one directory per target |
| `reports/` | Generated comparison reports |
| `analysis/` | Ghidra project, exports and experiments |

Machine-specific paths and notes belong in `AGENTS.local.md`, which is also ignored.

## Shared interfaces

Headers shared by several binaries go into `include/fs6/` and are included as
`<fs6/name.h>`. The directory does not exist yet. Place private headers next to
their sources. Use quoted local includes within a subsystem and module-relative
includes such as `"application/application.h"` across subsystems. Never reach
into another binary's private source tree.

The [module interface](original.md#module-interface) resembles that of Combat
Flight Simulator, but its host table is shorter. Verify each layout and slot
against the Flight Simulator 98 binaries before adopting a header from there.

## Adding a module

1. Record the filename, SHA-256 and source root in
   [reccmp-project.yml](../reccmp-project.yml). The report script finds the
   original below `original/` by its name and hash.
2. Add sources under `src/`: `src/modules/<ID>`, `src/sim/<ID>`,
   `src/english/<ID>` or `src/gauges/<ID>`, following the installation directory.
3. Create `scripts/build/<ID>.mak` following [SIM1.mak](../scripts/build/SIM1.mak).
   Set SOURCE relative to the module output directory. List one object per line
   in link order. Each compiled unit needs a unique stem within its module.
4. Add the ID to `targets` in [build.cmd](../build.cmd).
5. Build and report all targets and check that existing scores are unchanged.
   Document findings in `docs/modules/<ID>.md`.
