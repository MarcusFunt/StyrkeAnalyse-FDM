#pragma once
#include <cstdint>
struct BenchTestWatchdog {
  bool reset = false;
  void begin(uint32_t) {}
  void reload() {}
  bool isReset(bool) { return reset; }
};
inline BenchTestWatchdog IWatchdog;
