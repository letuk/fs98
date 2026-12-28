#ifndef FLTSIM98_APPLICATION_H
#define FLTSIM98_APPLICATION_H

#include <afxwin.h>

// Reconstructed class name. MFC supplies the inherited ABI and registration.
// The retail vtable also overrides InitInstance (slot 22, 0x00401110),
// Run (slot 23, 0x00401120) and ExitInstance (slot 28, 0x004010f0).
// These depend on the application runtime and are not reconstructed yet.
// VTABLE: FLTSIM98 0x00416020
class FlightSimApp : public CWinApp
{
public:
    FlightSimApp();

    DECLARE_MESSAGE_MAP()
};

extern FlightSimApp g_app;

// Compiler-generated members of the application class.
// SYNTHETIC: FLTSIM98 0x00401040
// FlightSimApp::_GetBaseMessageMap

// SYNTHETIC: FLTSIM98 0x00401050
// FlightSimApp::GetMessageMap

// SYNTHETIC: FLTSIM98 0x00401080
// FlightSimApp::`scalar deleting destructor'

// SYNTHETIC: FLTSIM98 0x004010a0
// FlightSimApp::~FlightSimApp

#endif
