// SPDX-License-Identifier: GPL-3.0-or-later
// Include the unmodified 4.5.1 target first. A WASM instance has no devices,
// concurrent tasks or real time clock. Rotor speed feedback is in Hz.
#pragma once
#include "platform.h"
#undef SIMULATOR_MULTITHREAD
#ifndef USE_RPM_FILTER
#define USE_RPM_FILTER
#endif
#ifndef USE_DYN_NOTCH_FILTER
#define USE_DYN_NOTCH_FILTER
#endif
#ifndef USE_DYN_IDLE
#define USE_DYN_IDLE
#endif
