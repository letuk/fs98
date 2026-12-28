# Invoked from build\<target>. Private includes are scoped to this module.
BUILD=..\..\scripts\build
CFLAGS=/nologo /W3 /Gz /O2 /Ob1 /MD /Z7 $(MODULE_FLAGS) /I..\..\include /I$(SOURCE) /c
!IFNDEF LINK_OPT
LINK_OPT=/opt:noref
!ENDIF
LINKFLAGS=/nologo /machine:i386 /subsystem:windows,4.0 /incremental:no $(LINK_OPT)

all: $(IMAGE)

!include dependencies.mak

$(IMAGE): $(OBJECTS) $(LIB_DEPS)
    link $(LINKFLAGS) /debug $(LDFLAGS) /pdb:$(TARGET).pdb /map:$(TARGET).map /out:$(IMAGE) @<<
$(OBJECTS)
$(LIBS)
<<
