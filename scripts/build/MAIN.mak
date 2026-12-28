TARGET=MAIN
IMAGE=MAIN.DLL
SOURCE=..\..\src\modules\MAIN
LDFLAGS=/dll /entry:DllMain@12 /base:0x10000000
LIBS=msvcrt.lib kernel32.lib user32.lib gdi32.lib

# Objects follow the retail address order.
OBJECTS= \
    entry.obj

!include ..\..\scripts\build\common.mak
