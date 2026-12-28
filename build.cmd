@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "targets=FLTSIM98 SIM1 MAIN"
if not "%~2"=="" goto usage
if /i "%~1"=="clean" goto clean
if /i "%~1"=="rebuild" call :clean
if /i "%~1"=="rebuild" if errorlevel 1 exit /b 1
set "selected="
if "%~1"=="" set "selected=%targets%"
if /i "%~1"=="rebuild" set "selected=%targets%"
for %%T in (%targets%) do if /i "%~1"=="%%T" set "selected=%%T"
if not defined selected goto usage
call scripts\build\environment.cmd || exit /b 1
for %%T in (%selected%) do call :module %%T || exit /b 1
exit /b 0

:module
if not exist "build\%1" mkdir "build\%1"
pushd "build\%1" || exit /b 1
"..\..\.venv\Scripts\python.exe" ..\..\scripts\build\dependencies.py %1 || goto failed
rem The PDB and the map are side products that NMAKE does not track.
set "force="
if not exist %1.pdb set "force=/A"
if not exist %1.map set "force=/A"
nmake /nologo %force% /f ..\..\scripts\build\%1.mak || goto failed
if not exist %1.pdb goto failed
popd
exit /b 0
:failed
popd
exit /b 1

:clean
".venv\Scripts\python.exe" scripts\build\clean.py
exit /b %errorlevel%

:usage
echo Usage: build.cmd [target^|clean^|rebuild] 1>&2
echo Targets: %targets% 1>&2
exit /b 1
