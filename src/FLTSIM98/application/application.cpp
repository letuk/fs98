#include "application.h"

// Original: FLTSIM98.EXE 0x00401060
// FUNCTION: FLTSIM98 0x00401060
FlightSimApp::FlightSimApp()
    : CWinApp(NULL)
{
}

// Original: FLTSIM98.EXE 0x00401040 (_GetBaseMessageMap)
// Original: FLTSIM98.EXE 0x00401050 (GetMessageMap)
// GLOBAL: FLTSIM98 0x00416000
// FlightSimApp::messageMap

// GLOBAL: FLTSIM98 0x00416008
// FlightSimApp::_messageEntries

BEGIN_MESSAGE_MAP(FlightSimApp, CWinApp)
END_MESSAGE_MAP()

// Original: FLTSIM98.EXE 0x004185b8 (application object)
// CRT initializer 0x004010b0 calls construction at 0x004010c0 and registers
// destruction via 0x004010d0. The atexit callback is at 0x004010e0.
// GLOBAL: FLTSIM98 0x004185b8
FlightSimApp g_app;
