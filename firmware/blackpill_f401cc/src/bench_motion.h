#pragma once
// Included only in the opt-in v3 bench image, after the v2 sensor helpers.
// This is an unloaded, uncoupled motor commissioning controller, not an E-stop.
enum class BenchPhase : uint8_t { Idle, Armed, EnableWait, Jog, Settle, Done, Fault };
struct BenchMove {
  BenchPhase phase = BenchPhase::Idle;
  const char* fault = "";
  uint32_t pulsesPerTurn = 0, lastKeep = 0, since = 0, pulseAt = 0, lastLoop = 0;
  uint32_t lastEncoder = 0, threshold = 0;
  int32_t target = 0, emitted = 0, errorMilli = 0, measured = 0;
  int encoderSign = 0, badCount = 0;
  unsigned settledGood = 0;
  bool dirty = true;
} bench;

constexpr uint32_t BenchKeepMs = 300, BenchMaxGapMs = 55, BenchPulseMs = 10;
constexpr uint32_t BenchEnableMs = 40, BenchSettleMs = 120, BenchDeadlineMs = 1700;

const char* benchState() {
  switch (bench.phase) {
    case BenchPhase::Idle: return "idle";
    case BenchPhase::Armed: return "armed";
    case BenchPhase::EnableWait: return "enable_wait";
    case BenchPhase::Jog: return "jog";
    case BenchPhase::Settle: return "settling";
    case BenchPhase::Done: return "done";
    case BenchPhase::Fault: return "fault";
  }
  return "fault";
}
bool benchActive() {
  return bench.phase == BenchPhase::Armed || bench.phase == BenchPhase::EnableWait ||
    bench.phase == BenchPhase::Jog || bench.phase == BenchPhase::Settle;
}
void benchOff() {
  digitalWrite(DriverEn, HIGH);
  digitalWrite(Step, LOW);
}
void benchFault(const char* reason) {
  benchOff();
  if (bench.phase == BenchPhase::Fault) return;
  bench.phase = BenchPhase::Fault;
  bench.fault = reason;
  bench.dirty = true;
}
bool benchInterlocks(uint32_t now) {
  if (digitalRead(StopButton) == LOW || stopLatched) benchFault("stop_input");
  else if (digitalRead(LowerEndstop) == HIGH) benchFault("lower_endstop");
  else if (!opened || !Serial.dtr()) benchFault("usb_lost");
  else if (now - bench.lastKeep >= BenchKeepMs) benchFault("keepalive_expired");
  else if (now - bench.lastLoop > BenchMaxGapMs) benchFault("control_gap");
  else if (!encoderFieldOk || !encoderReferenced || now - encoderAt > BenchMaxGapMs)
    benchFault("encoder_invalid");
  return bench.phase != BenchPhase::Fault;
}
void benchPoll() {
  const uint32_t now = millis();
  if (benchActive() && benchInterlocks(now)) {
    if (encoderAt != bench.lastEncoder) {
      // Called after encoder polling and before any new rising STEP edge.
      bench.lastEncoder = encoderAt;
      bench.measured = encoderDelta;
      const int64_t actual = static_cast<int64_t>(bench.measured)*bench.encoderSign;
      const int64_t errorNumerator = actual*bench.pulsesPerTurn - static_cast<int64_t>(bench.emitted)*4096;
      const int64_t magnitude = errorNumerator < 0 ? -errorNumerator : errorNumerator;
      const int64_t milli = errorNumerator*1000 / bench.pulsesPerTurn;
      bench.errorMilli = milli > INT32_MAX ? INT32_MAX : milli < INT32_MIN ? INT32_MIN : static_cast<int32_t>(milli);
      if (magnitude >= static_cast<int64_t>(bench.threshold)*bench.pulsesPerTurn) {
        const int sign = errorNumerator < 0 ? -1 : 1;
        bench.badCount = bench.badCount*sign > 0 ? bench.badCount+sign : sign;
        bench.settledGood = 0;
        if (bench.badCount >= 3 || bench.badCount <= -3) benchFault("MOTOR_POSITION_MISMATCH");
      } else {
        bench.badCount = 0;
        if (bench.phase == BenchPhase::Settle || bench.phase == BenchPhase::EnableWait) ++bench.settledGood;
      }
    }
    if (bench.phase != BenchPhase::Armed && benchActive() && now - bench.since >= BenchDeadlineMs)
      benchFault("move_deadline");
    if (bench.phase == BenchPhase::EnableWait && now - bench.since >= BenchEnableMs && bench.settledGood >= 3) {
      bench.phase = BenchPhase::Jog;
      bench.dirty = true;
    }
    if (bench.phase == BenchPhase::Jog && now - bench.pulseAt >= BenchPulseMs && benchInterlocks(now)) {
      // No catch-up pulses if software was delayed. Keep a minimum period in
      // microseconds too, because millisecond timestamps truncate.
      const uint32_t us = micros();
      static uint32_t lastEdgeUs = 0;
      if (us - lastEdgeUs >= BenchPulseMs*1000) {
        bench.pulseAt = now;
        lastEdgeUs = us;
        const auto mask = __get_PRIMASK();
        __disable_irq();
        digitalWrite(Step, HIGH);
        delayMicroseconds(5);
        digitalWrite(Step, LOW);
        __set_PRIMASK(mask);
        bench.emitted += bench.target > 0 ? 1 : -1;
        if (bench.emitted == bench.target) {
          bench.phase = BenchPhase::Settle;
          bench.settledGood = 0;
          bench.dirty = true;
        }
      }
    }
    if (bench.phase == BenchPhase::Settle && now - bench.pulseAt >= BenchSettleMs && bench.settledGood >= 3) {
      benchOff();
      bench.phase = BenchPhase::Done;
      bench.dirty = true;
    }
  }
  bench.lastLoop = now;
}

void benchReport() {
  char line[FrameSize];
  queue(line, snprintf(line, sizeof(line),
    "{\"type\":\"motor\",\"state\":\"%s\",\"fault\":\"%s\",\"target_pulses\":%ld,"
    "\"issued_pulses\":%ld,\"pulses_per_turn\":%lu,\"encoder_sign\":%d,"
    "\"shaft_delta_counts\":%ld,\"error_millicounts\":%ld,\"encoder_t_ms\":%lu}",
    benchState(), bench.fault, static_cast<long>(bench.target), static_cast<long>(bench.emitted),
    static_cast<unsigned long>(bench.pulsesPerTurn), bench.encoderSign, static_cast<long>(bench.measured),
    static_cast<long>(bench.errorMilli), static_cast<unsigned long>(bench.lastEncoder)));
  bench.dirty = false;
}

// Exact, bounded decimal fields; signs are allowed only on signed arguments.
bool benchInteger(char*& p, int32_t& value, bool signedField) {
  const bool neg = signedField && *p == '-';
  if (neg) ++p;
  if (*p < '0' || *p > '9') return false;
  value = 0;
  unsigned n = 0;
  while (*p >= '0' && *p <= '9') {
    if (++n > 9) return false;
    value = value*10 + (*p++ - '0');
  }
  if (neg) value = -value;
  return *p == 0 || *p == ' ';
}
bool benchField(char*& p, int32_t& value, bool signedField = false) {
  if (*p != ' ') return false;
  ++p;
  return benchInteger(p, value, signedField);
}
bool benchCommand(char* cmd, char* args) {
  const bool config = strcmp(cmd,"BCONFIG") == 0, arm = strcmp(cmd,"BARM") == 0;
  const bool jog = strcmp(cmd,"BJOG") == 0, keep = strcmp(cmd,"BKEEP") == 0, stop = strcmp(cmd,"BSTOP") == 0;
  if (!(config || arm || jog || keep || stop)) return false;
  int32_t id=0, a=0, b=0, sign=0, threshold=0;
  if (!benchInteger(args,id,false) || id == 0) return true;
  if ((config && (!benchField(args,a) || !benchField(args,b) || !benchField(args,sign,true) ||
                  !benchField(args,threshold))) || (jog && !benchField(args,a,true)) || *args) {
    ack(id,cmd,false,"bad_arguments");
    return true;
  }
  const uint32_t now = millis();
  if (benchActive()) benchInterlocks(now);
  const char* reason = "accepted";
  bool ok = false;
  if (stop) {
    benchFault("operator_stop");
    ok = true;
  } else if (bench.phase == BenchPhase::Fault) {
    reason = "fault_latched_reset_required";
  } else if (config) {
    if (benchActive()) reason = "already_armed";
    else if ((a != 200 && a != 400) || (b != 8 && b != 16 && b != 32 && b != 64) ||
             (sign != 1 && sign != -1) || threshold < 3 || threshold > 10 || 2*threshold*a >= 4096)
      reason = "invalid_motor_config";
    else {
      bench.pulsesPerTurn = a*b;
      bench.encoderSign = sign;
      bench.threshold = threshold;
      ok = true;
    }
  } else if (arm) {
    if (benchActive()) reason = "already_armed";
    else if (!bench.pulsesPerTurn) reason = "configure_motor_first";
    else if (!encoderFieldOk || now - encoderAt > EncoderPollMs + 5 || stopLatched ||
             digitalRead(StopButton) == LOW || lowerEndstopOpen || digitalRead(LowerEndstop) == HIGH ||
             now - lowerEndstopChangedAt < EndstopDebounceMs || !Serial.dtr())
      reason = "interlocks_not_ready";
    else {
      encoderDelta = 0;
      ++encoderReference;
      encoderReferenced = true;
      bench.phase = BenchPhase::Armed;
      bench.lastEncoder = encoderAt;
      bench.lastLoop = bench.lastKeep = now;
      bench.emitted = bench.target = bench.errorMilli = bench.measured = bench.badCount = 0;
      bench.settledGood = 0;
      ok = true;
    }
  } else if (keep && benchActive()) {
    bench.lastKeep = now;
    ok = true;
  } else if (jog && bench.phase == BenchPhase::Armed) {
    const auto maxPulses = static_cast<int32_t>(bench.pulsesPerTurn/8);
    if (!a || a > 128 || a < -128 || a > maxPulses || a < -maxPulses) reason = "jog_out_of_range";
    else {
      digitalWrite(Direction,a > 0 ? HIGH : LOW);
      bench.target = a;
      bench.settledGood = 0;
      bench.phase = BenchPhase::EnableWait;
      bench.since = bench.pulseAt = now;
      digitalWrite(DriverEn,LOW);
      ok = true;
    }
  } else reason = "arm_first";
  ack(id,cmd,ok,reason);
  bench.dirty = true;
  return true;
}
