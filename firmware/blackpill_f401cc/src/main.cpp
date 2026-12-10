#include <Arduino.h>
#include <Wire.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#ifdef FDM_BENCH_MOTION
#include <IWatchdog.h>
#endif

// Default sensor-only image: no code path enables the driver or emits STEP.
// FDM_BENCH_MOTION is a separate, deliberately incompatible commissioning image. Keep motor VM disconnected; PB0 requires an external
// ENN-to-VIO pull-up to hold disabled while the MCU pin is high impedance.
constexpr uint8_t DriverEn = PB0, Step = PB15, Direction = PA1, StopButton = PB12, LowerEndstop = PB1;
constexpr uint8_t EncoderScl = PB6, EncoderSda = PB7, EncoderAddress = 0x36;
constexpr uint32_t HxSettleMs = 400, HxStaleMs = 350;
constexpr uint32_t EncoderPollMs = 20, EncoderGapMs = 100;
constexpr uint32_t EndstopDebounceMs = 25;
constexpr uint32_t HeartbeatMs = 100, HelloMs = 1000;
#ifdef FDM_BENCH_MOTION
constexpr size_t CommandSize = 64;
#else
constexpr size_t CommandSize = 32;
#endif
constexpr size_t TxSize = 4096, FrameSize = 704;

struct Hx {
  uint8_t data, clock;
  uint32_t settleFrom = 0, sampledAt = 0, index = 0, faults = 0;
  int32_t raw = 0;
  bool seen = false, fault = false;
};
Hx left{PB8, PB9}, right{PB13, PB14};
uint32_t encoderAt = 0, encoderPollAt = 0, encoderReference = 0;
uint16_t encoderRaw = 0;
int32_t encoderDelta = 0;
bool encoderBusOk = false, encoderFieldOk = false, encoderReferenced = false;
int encoderStatus = -1;
uint32_t sequence = 0, lastSample = 0, lastHello = 0, drops = 0, formatFaults = 0;
bool opened = false, stopLatched = false;
char tx[TxSize], commands[CommandSize];
size_t txHead = 0, txTail = 0, cmdLength = 0;
bool discard = false;
char deviceId[25];
bool lowerEndstopOpen = true;
uint32_t lowerEndstopChangedAt = 0;
uint32_t lowerEndstopEdges = 0;

bool pollLowerEndstop() {
  // COM/NC to GND: high is hit OR open wire, not proof of home.
  const bool open = digitalRead(LowerEndstop) == HIGH;
  if (open == lowerEndstopOpen) return false;
  lowerEndstopOpen = open;
  lowerEndstopChangedAt = millis();
  ++lowerEndstopEdges;
  return true;
}

void queue(const char* body, int length) {
  if (length <= 0 || static_cast<size_t>(length) >= FrameSize) { ++formatFaults; return; }
  if (!opened) return;
  const auto size = static_cast<size_t>(length);
  const size_t free = (txTail + TxSize - txHead - 1) % TxSize;
  if (size + 1 > free) { ++drops; return; }
  for (size_t i = 0; i < size; ++i) {
    tx[txHead] = body[i];
    txHead = (txHead + 1) % TxSize;
  }
  tx[txHead] = '\n';
  txHead = (txHead + 1) % TxSize;
}

void flushTx() {
  const int room = Serial.availableForWrite();
  if (room <= 0 || txTail == txHead) return;
  const size_t contiguous = txHead > txTail ? txHead - txTail : TxSize - txTail;
  const size_t count = contiguous < static_cast<size_t>(room) ? contiguous : static_cast<size_t>(room);
  const size_t written = Serial.write(reinterpret_cast<const uint8_t*>(tx + txTail), count);
  txTail = (txTail + written) % TxSize;
}

void hello() {
  char line[FrameSize];
#ifdef FDM_BENCH_MOTION
  queue(line, snprintf(line, sizeof(line),
    "{\"type\":\"hello\",\"protocol\":\"fdm-loadrig-bench\",\"protocol_version\":3,\"firmware_version\":\"0.3.0-bench\",\"device_id\":\"%s\",\"motion_enabled\":true}", deviceId));
#else
  queue(line, snprintf(line, sizeof(line),
    "{\"type\":\"hello\",\"protocol\":\"fdm-loadrig\",\"protocol_version\":2,\"firmware_version\":\"0.2.1\",\"device_id\":\"%s\",\"motion_enabled\":false}", deviceId));
#endif
}
void ack(uint32_t id, const char* command, bool ok, const char* reason) {
  char line[FrameSize];
  queue(line, snprintf(line, sizeof(line),
    "{\"type\":\"ack\",\"id\":%lu,\"cmd\":\"%s\",\"ok\":%s,\"reason\":\"%s\",\"encoder_reference\":%lu}",
    static_cast<unsigned long>(id), command, ok ? "true" : "false", reason, static_cast<unsigned long>(encoderReference)));
}

bool readHx(Hx& h) {
  if (digitalRead(h.data) != LOW) {
    if (h.fault) { h.fault = false; h.settleFrom = millis(); }
    return false;
  }
  if (h.fault) return false; // stuck low until a genuine return-high
  const uint32_t readyObservedAt = millis();
  uint32_t value = 0;
  // T1 >= 0.1 us after observed DOUT. Protect only each high phase, not
  // the whole read, so interrupts can run safely with SCK held low.
  delayMicroseconds(1);
  for (unsigned bit = 0; bit < 25; ++bit) {
    const auto mask = __get_PRIMASK();
    __disable_irq();
    digitalWrite(h.clock, HIGH);
    delayMicroseconds(1);
    if (bit < 24) value = (value << 1) | (digitalRead(h.data) == HIGH ? 1u : 0u);
    digitalWrite(h.clock, LOW);
    __set_PRIMASK(mask);
    delayMicroseconds(1);
  }
  if (digitalRead(h.data) != HIGH) {
    ++h.faults;
    h.fault = true;
    h.seen = false;
    return false;
  }
  // 25th pulse selects A/128 for the next conversion. Conservatively allow
  // 400 ms even on 80 SPS or after recovery on an unknown MH variant.
  if (readyObservedAt - h.settleFrom < HxSettleMs) return false;
  h.raw = static_cast<int32_t>(value & 0x7FFFFFu) - ((value & 0x800000u) ? 8388608 : 0);
  h.sampledAt = readyObservedAt;
  ++h.index;
  h.seen = true;
  return true;
}

bool readEncoderRegister(uint8_t address, uint8_t* dst, uint8_t count) {
  Wire.beginTransmission(EncoderAddress);
  Wire.write(address);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(EncoderAddress, count) != count) return false;
  for (unsigned i = 0; i < count; ++i) {
    const int value = Wire.read();
    if (value < 0) return false;
    dst[i] = static_cast<uint8_t>(value);
  }
  return true;
}

void pollEncoder() {
  if (millis() - encoderPollAt < EncoderPollMs) return;
  encoderPollAt = millis();
  uint8_t status = 0, angle[2] = {};
  encoderBusOk = readEncoderRegister(0x0B, &status, 1)
    && readEncoderRegister(0x0C, angle, 2);
  encoderStatus = encoderBusOk ? status : -1;
  encoderFieldOk = encoderBusOk && (status & 0x38) == 0x20;
  if (!encoderFieldOk) { encoderReferenced = false; return; }
  const uint32_t now = millis();
  const uint32_t elapsed = now - encoderAt;
  const uint16_t raw = ((angle[0] << 8) | angle[1]) & 0xFFF;
  int32_t delta = static_cast<int32_t>(raw) - encoderRaw;
  if (delta > 2048) delta -= 4096;
  if (delta < -2048) delta += 4096;
  // For slow, hand-turned sensor bring-up only: reject discontinuities
  // outside 4 rev/s plus 8 codes of margin or a gap >100 ms.
  const uint32_t bound = (elapsed <= EncoderGapMs) ? elapsed * 4096u * 4u / 1000u + 8u : 0;
  const uint32_t magnitude = static_cast<uint32_t>(delta < 0 ? -delta : delta);
  if (encoderReferenced && (elapsed > EncoderGapMs || magnitude >= 2048 || magnitude > bound))
    encoderReferenced = false;
  if (encoderReferenced) {
    const auto total = static_cast<int64_t>(encoderDelta) + delta;
    if (total < INT32_MIN || total > INT32_MAX) encoderReferenced = false;
    else encoderDelta = static_cast<int32_t>(total);
  }
  encoderAt = now;
  encoderRaw = raw;
}

const char* jsonBool(bool value) { return value ? "true" : "false"; }
void sample(bool leftNew, bool rightNew) {
  char line[FrameSize];
  const uint32_t now = millis();
  const uint32_t leftAge = left.seen ? now - left.sampledAt : 999999u;
  const uint32_t rightAge = right.seen ? now - right.sampledAt : 999999u;
  const bool leftValid = left.seen && leftAge <= HxStaleMs && left.raw > -8388608 && left.raw < 8388607;
  const bool rightValid = right.seen && rightAge <= HxStaleMs && right.raw > -8388608 && right.raw < 8388607;
  const bool angleFresh = encoderFieldOk && now - encoderAt <= EncoderGapMs;
  queue(line, snprintf(line, sizeof(line),
    "{\"type\":\"sample\",\"seq\":%lu,\"t_ms\":%lu,"
    "\"left_t_ms\":%lu,\"right_t_ms\":%lu,\"left_new\":%s,\"right_new\":%s,"
    "\"left_age_ms\":%lu,\"right_age_ms\":%lu,\"left_raw\":%ld,\"right_raw\":%ld,"
    "\"left_valid\":%s,\"right_valid\":%s,\"left_index\":%lu,\"right_index\":%lu,"
    "\"left_faults\":%lu,\"right_faults\":%lu,\"encoder_ok\":%s,\"encoder_status\":%d,"
    "\"encoder_t_ms\":%lu,\"position_valid\":%s,\"encoder_raw\":%u,"
    "\"encoder_delta_counts\":%ld,\"encoder_reference\":%lu,\"stop_latched\":%s,"
    "\"lower_endstop_open\":%s,\"lower_endstop_stable\":%s,\"lower_endstop_edges\":%lu,"
    "\"tx_dropped\":%lu,\"format_faults\":%lu}",
    static_cast<unsigned long>(++sequence), static_cast<unsigned long>(now),
    static_cast<unsigned long>(left.sampledAt), static_cast<unsigned long>(right.sampledAt),
    jsonBool(leftNew), jsonBool(rightNew), static_cast<unsigned long>(leftAge), static_cast<unsigned long>(rightAge),
    static_cast<long>(left.raw), static_cast<long>(right.raw), jsonBool(leftValid), jsonBool(rightValid),
    static_cast<unsigned long>(left.index), static_cast<unsigned long>(right.index),
    static_cast<unsigned long>(left.faults), static_cast<unsigned long>(right.faults),
    jsonBool(angleFresh), encoderStatus, static_cast<unsigned long>(encoderAt), jsonBool(angleFresh && encoderReferenced),
    static_cast<unsigned int>(encoderRaw), static_cast<long>(encoderDelta),
    static_cast<unsigned long>(encoderReference), jsonBool(stopLatched),
    jsonBool(lowerEndstopOpen), jsonBool(now - lowerEndstopChangedAt >= EndstopDebounceMs),
    static_cast<unsigned long>(lowerEndstopEdges),
    static_cast<unsigned long>(drops), static_cast<unsigned long>(formatFaults)));
}

#ifdef FDM_BENCH_MOTION
#include "bench_motion.h"
#endif

void command(char* line) {
  // Protocol v2: exact "STATUS <id>" / "ZERO <id>" ASCII lines. No JSON
  // substring parser, opaque input reflected back, or motion verbs.
  char* arg = strchr(line, ' ');
  if (!arg) return;
  *arg++ = 0;
#ifdef FDM_BENCH_MOTION
  if (benchCommand(line,arg)) return;
#endif
  uint32_t id = 0;
  const size_t digits = strlen(arg);
  if (!digits || digits > 9) return;
  for (const char* p = arg; *p; ++p) {
    if (*p < '0' || *p > '9') return;
    id = id * 10u + static_cast<uint32_t>(*p - '0');
  }
  if (!id) return;
  if (strcmp(line, "STATUS") == 0) {
#ifdef FDM_BENCH_MOTION
    ack(id, "STATUS", true, "bench"); benchReport(); return;
#else
    ack(id, "STATUS", true, "sensor-only"); return;
#endif
  }
  if (strcmp(line, "ZERO") == 0) {
#ifdef FDM_BENCH_MOTION
    if (benchActive()) { ack(id, "ZERO", false, "bench_armed"); return; }
#endif
    if (!encoderFieldOk || millis() - encoderAt > EncoderGapMs) {
      ack(id, "ZERO", false, "encoder_not_valid"); return;
    }
    encoderDelta = 0;
    ++encoderReference;
    encoderReferenced = true;
    ack(id, "ZERO", true, "referenced");
    return;
  }
#ifdef FDM_BENCH_MOTION
  ack(id, "UNSUPPORTED", false, "unsupported_bench_command");
#else
  ack(id, "UNSUPPORTED", false, "sensor_only_no_motion");
#endif
}

void readCommands() {
  // Bounded work even if a host continuously writes to the port.
  for (unsigned n = 0; n < 32 && Serial.available() > 0; ++n) {
    const int ch = Serial.read();
    if (ch == '\n') {
      if (!discard && cmdLength) { commands[cmdLength] = 0; command(commands); }
      cmdLength = 0;
      discard = false;
    } else if (ch < 32 || ch > 126 || cmdLength + 1 >= CommandSize) {
      discard = true;
    } else if (!discard) commands[cmdLength++] = static_cast<char>(ch);
  }
}

void setup() {
  pinMode(DriverEn, INPUT_PULLUP);
  digitalWrite(DriverEn, HIGH);
  pinMode(DriverEn, OUTPUT);
  pinMode(Step, INPUT_PULLDOWN);
  digitalWrite(Step, LOW);
  pinMode(Step, OUTPUT);
  pinMode(Direction, INPUT_PULLDOWN);
#ifdef FDM_BENCH_MOTION
  digitalWrite(Direction, LOW);
  pinMode(Direction, OUTPUT);
  if (IWatchdog.isReset(true)) benchFault("watchdog_reset");
  IWatchdog.begin(125000);
#endif
  pinMode(StopButton, INPUT_PULLUP);
  pinMode(LowerEndstop, INPUT_PULLUP);
  lowerEndstopOpen = digitalRead(LowerEndstop) == HIGH;
  lowerEndstopChangedAt = millis();
  for (Hx* sensor : {&left, &right}) {
    pinMode(sensor->data, INPUT);
    pinMode(sensor->clock, INPUT_PULLDOWN);
    digitalWrite(sensor->clock, LOW);
    pinMode(sensor->clock, OUTPUT);
    sensor->settleFrom = millis();
  }
  snprintf(deviceId, sizeof(deviceId), "%08lx%08lx%08lx",
    static_cast<unsigned long>(HAL_GetUIDw0()), static_cast<unsigned long>(HAL_GetUIDw1()),
    static_cast<unsigned long>(HAL_GetUIDw2()));
  Serial.begin(115200);
  Wire.setSCL(EncoderScl);
  Wire.setSDA(EncoderSda);
  Wire.begin();
  Wire.setClock(100000);
}

void loop() {
  if (digitalRead(StopButton) == LOW) stopLatched = true;
  const bool limitChanged = pollLowerEndstop();
  const bool dtr = Serial.dtr();
  if (dtr != opened) {
#ifdef FDM_BENCH_MOTION
    if (!dtr && benchActive()) benchFault("usb_lost");
    bench.dirty = true;
#endif
    opened = dtr;
    txHead = txTail = cmdLength = 0;
    discard = false;
    encoderReferenced = false;
    if (opened) { hello(); lastHello = millis(); }
  }
#ifdef FDM_BENCH_MOTION
  if (benchActive()) benchInterlocks(millis());
#endif
  if (opened) readCommands();
  const bool leftNew = readHx(left), rightNew = readHx(right);
  pollEncoder();
#ifdef FDM_BENCH_MOTION
  benchPoll();
#endif
  const auto now = millis();
  if (opened && (leftNew || rightNew || limitChanged || now - lastSample >= HeartbeatMs)) {
    sample(leftNew, rightNew);
#ifdef FDM_BENCH_MOTION
    if (bench.dirty || benchActive() || bench.phase == BenchPhase::Fault) benchReport();
#endif
    lastSample = now;
  }
  if (opened && now - lastHello >= HelloMs) { hello(); lastHello = now; }
  if (opened) flushTx();
#ifdef FDM_BENCH_MOTION
  IWatchdog.reload();
#endif
}
