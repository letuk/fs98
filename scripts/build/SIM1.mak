TARGET=SIM1
IMAGE=SIM1.sim
SOURCE=..\..\src\sim\SIM1
LDFLAGS=/dll /entry:DllMain@12 /base:0x22000000
LIBS=msvcrt.lib kernel32.lib

# Use a linker thunk for DisableThreadLibraryCalls, the only kernel32 import.
MODULE_FLAGS=/D_KERNEL32_

# Objects follow the retail address order.
OBJECTS= \
    entry.obj

!include ..\..\scripts\build\common.mak
