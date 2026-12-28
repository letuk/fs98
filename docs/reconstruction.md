# Reconstruction workflow

Read [AGENTS.md](../AGENTS.md) before changing reconstructed source. Start from
a clean build and record the scores.

1. Pick a function and study its disassembly, callers and data accesses.
   Check whether Combat Flight Simulator has a counterpart, then verify it
   against the Flight Simulator 98 binary. Similar code can differ in detail.
2. Write the function in the owning module with both annotations:

   ```cpp
   // Original: SIM1.sim 0x22001000
   // FUNCTION: SIM1 0x22001000
   ```

3. Add a new translation unit to the object list in `scripts/build/<target>.mak`.
4. Compare the unit with [match_object.py](building.md#comparing-single-units).
5. Build, run the report and check that other functions kept their scores.

Use `GLOBAL`, `VTABLE`, `LIBRARY` and `SYNTHETIC` markers for data, virtual
tables, statically linked code and compiler-generated functions. Check the
marker syntax with `.venv\Scripts\reccmp-decomplint.exe src`.

## Headless analysis

Set `GHIDRA_HOME` to the Ghidra installation. The project in `analysis/` is local.
To create it with the current targets:

```powershell
New-Item -ItemType Directory -Force analysis
& "$env:GHIDRA_HOME\support\analyzeHeadless.bat" "$PWD\analysis" FS98 `
  -import "$PWD\original\Flight Simulator\FLTSIM98.EXE" `
  "$PWD\original\Flight Simulator\SIM\SIM1.sim" `
  "$PWD\original\Flight Simulator\Modules\MAIN.DLL"
```

`ExportFunctions.java` writes the decompiler output of one program. The first
argument is the output path. Optional second and third arguments restrict the
entry VA range (inclusive start, exclusive end). The output is evidence to
review, not reconstructed source.

```powershell
& "$env:GHIDRA_HOME\support\analyzeHeadless.bat" "$PWD\analysis" FS98 `
  -process SIM1.sim -noanalysis -scriptPath "$PWD\scripts\analysis" `
  -postScript ExportFunctions.java "$PWD\analysis\SIM1.c"
```

For focused disassembly or raw data without Ghidra, use `inspect_image.py`. It
labels import operands. The end address is exclusive.

```powershell
.venv\Scripts\python.exe scripts/analysis/inspect_image.py "original/Flight Simulator/FLTSIM98.EXE" 0x401040 0x401140
```

`find_library_functions.py` searches COFF libraries for the body of a retail
function. Use it to recognize statically linked code before reconstructing it.
