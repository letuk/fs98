<#
.SYNOPSIS
Creates .venv and extracts the Visual C++ 5.0 toolchain into tools\vc5.

.DESCRIPTION
Run once after cloning. Nothing is installed system-wide. The Python environment
needs uv, which also supplies Python 3.14 if it is missing. Steps whose result
already exists are skipped.

.PARAMETER VisualCIso
Image of the Visual C++ 5.0 CD (VCPP-5.00.iso). Only needed for the toolchain step.
#>
param([string]$VisualCIso)

$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath("$PSScriptRoot\..")
$venv = Join-Path $root '.venv'
$vc5 = Join-Path $root 'tools\vc5'

if (!(Test-Path -LiteralPath "$venv\Scripts\python.exe")) {
    & uv venv --python 3.14 $venv
    if ($LASTEXITCODE -ne 0) { throw 'Creating .venv failed.' }
}
& uv pip install --python "$venv\Scripts\python.exe" -r "$root\requirements.txt"
if ($LASTEXITCODE -ne 0) { throw 'Installing requirements.txt failed.' }

if (!(Test-Path -LiteralPath "$vc5\DEVSTUDIO\VC\BIN\CL.EXE")) {
    if (!$VisualCIso) { throw 'Pass the Visual C++ 5.0 CD image with -VisualCIso.' }
    $iso = (Resolve-Path -LiteralPath $VisualCIso).Path
    New-Item -ItemType Directory -Force -Path $vc5 | Out-Null
    # The bsdtar that ships with Windows reads ISO images. The media layout is preserved.
    $members = @(
        'DEVSTUDIO/VC/BIN'
        'DEVSTUDIO/VC/INCLUDE'
        'DEVSTUDIO/VC/LIB'
        'DEVSTUDIO/VC/MFC/INCLUDE'
        'DEVSTUDIO/VC/MFC/LIB/MFC42.LIB'
        'DEVSTUDIO/VC/MFC/LIB/MFCS42.LIB'
        'DEVSTUDIO/VC/MFC/LIB/MFCS42.PDB'
        'DEVSTUDIO/VC/REDIST/MSVCP50.DLL'
        'DEVSTUDIO/VC/REDIST/MSVCRT.DLL'
        'DEVSTUDIO/SHAREDIDE/BIN/MSDIS100.DLL'
        'DEVSTUDIO/SHAREDIDE/BIN/MSPDB50.DLL'
        'DEVSTUDIO/SHAREDIDE/BIN/RC.EXE'
        'DEVSTUDIO/SHAREDIDE/BIN/RCDLL.DLL'
    )
    & "$env:SystemRoot\System32\tar.exe" -xf $iso -C $vc5 @members
    if ($LASTEXITCODE -ne 0) { throw 'Extracting the toolchain failed.' }
}
Write-Host 'Setup complete.'
