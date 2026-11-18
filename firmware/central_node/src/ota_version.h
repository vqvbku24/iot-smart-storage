#pragma once

#include "config.h"

#ifdef FW_OVERRIDE_VERSION
#undef FW_VERSION
#define FW_VERSION FW_OVERRIDE_VERSION
#endif

#ifndef FW_VERSION
#define FW_VERSION "1.0.0-ota-test"
#endif

#ifndef FW_BUILD_MARKER
#define FW_BUILD_MARKER "OTA_TEST_A_2026"
#endif
