TARGET=FLTSIM98
IMAGE=FLTSIM98.EXE
SOURCE=..\..\src\FLTSIM98
LDFLAGS=/base:0x400000 /entry:WinMainCRTStartup /include:_atexit
# Retail resolves operator delete from MSVCRT, so the CRT precedes MFC.
LIBS=kernel32.lib user32.lib gdi32.lib msvcrt.lib mfcs42.lib mfc42.lib

MODULE_FLAGS=/GX /DSTRICT /D_AFXDLL

# Objects follow the retail address order.
OBJECTS= \
    application.obj

!include ..\..\scripts\build\common.mak
