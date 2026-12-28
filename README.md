# Flight Simulator 98 reconstruction

This project reconstructs Microsoft Flight Simulator 98 with the Visual C++ 5.0
toolchain. It has just started and covers the first functions of three binaries.
Matching is measured with [reccmp](https://github.com/isledecomp/reccmp).

| Target | Original | Contents |
| --- | --- | --- |
| `FLTSIM98` | `FLTSIM98.EXE` | Host application, module loader and platform services |
| `SIM1` | `SIM/SIM1.sim` | Flight dynamics |
| `MAIN` | `Modules/MAIN.DLL` | Menu commands and settings |

The retail files are not part of this repository. Place your own installation
under `original/Flight Simulator/`.

## Quick start

Run these commands from the repository root in PowerShell. The setup needs
[uv](https://docs.astral.sh/uv/) and an image of the Visual C++ 5.0 CD.

```powershell
.\scripts\setup.ps1 -VisualCIso <path to VCPP-5.00.iso>
.\build.cmd
.\report.cmd
```

Open `reports/index.html` for the overview. It links to the searchable assembly
differences of each target.

## Project guide

- [Builds and reports](docs/building.md)
- [Project layout and adding modules](docs/architecture.md)
- [Retail binaries](docs/original.md)
- [Toolchain evidence and setup](docs/toolchain.md)
- [Source reconstruction and Ghidra](docs/reconstruction.md)

The [Combat Flight Simulator reconstruction](https://github.com/letuk/cfs) covers
a later product built on the same module interface and is a useful reference.
