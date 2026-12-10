#include <Arduino.h>
#include <Wire.h>
#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// Pin assignments match the Black Pill / load-rig wiring guide.
constexpr uint8_t HX_L_DT = PB8;
constexpr uint8_t HX_L_SCK = PB9;
constexpr uint8_t HX_R_DT = PB13;
constexpr uint8_t HX_R_SCK = PB14;
constexpr uint8_t AS5600_SCL = PB6;
constexpr uint8_t AS5600_SDA = PB7;
constexpr uint8_t TMC_STEP = PB15;
constexpr uint8_t TMC_DIR = PA1;
constexpr uint8_t TMC_EN = PA6;  // Active low.
constexpr uint8_t STOP_BUTTON = PB12;  // Active low, software stop only.

constexpr uint8_t AS5600_ADDRESS = 0x36;
constexpr uint8_t AS5600_ANGLE_REGISTER = 0x0C;
constexpr uint32_t ENCODER_POLL_MS = 20;
constexpr uint32_t SAMPLE_HEARTBEAT_MS = 100;
constexpr uint32_t MAX_STEP_RATE_SPS = 300;
constexpr int32_t MAX_MOVE_STEPS = 2000;
constexpr uint32_t MAX_MOVE_DURATION_MS = 5000;
constexpr uint32_t HELLO_REPEAT_MS = 2000;
constexpr uint32_t HX711_SCK_HIGH_US = 1;
constexpr uint32_t STEP_PULSE_US = 3;
constexpr size_t COMMAND_BUFFER_SIZE = 160;
constexpr size_t TX_BUFFER_SIZE = 448;
constexpr size_t USB_TX_RING_SIZE = 2048;

int32_t leftRaw = 0;
int32_t rightRaw = 0;
bool haveLeftSample = false;
bool haveRightSample = false;
uint32_t leftSampleMs = 0;
uint32_t rightSampleMs = 0;
uint32_t sampleSequence = 0;
uint32_t lastHelloMs = 0;
uint32_t lastSampleEmitMs = 0;

bool encoderOk = false;
bool encoderPositionValid = false;
bool encoderSeeded = false;
bool encoderSeenOnce = false;
uint16_t encoderRaw = 0;
uint16_t previousEncoderRaw = 0;
int32_t encoderDeltaCounts = 0;
uint32_t lastEncoderPollMs = 0;

bool driverArmed = false;
bool moving = false;
bool stepPinHigh = false;
uint32_t remainingSteps = 0;
uint32_t stepIntervalUs = 0;
uint32_t nextStepUs = 0;
uint32_t stepHighAtUs = 0;

char commandBuffer[COMMAND_BUFFER_SIZE];
size_t commandLength = 0;
bool discardCommand = false;
char usbTxRing[USB_TX_RING_SIZE];
size_t usbTxHead = 0;
size_t usbTxTail = 0;

bool buttonLastReading = HIGH;
bool buttonStableState = HIGH;
uint32_t buttonChangedAtMs = 0;

static inline bool timeReached(uint32_t now, uint32_t target) {
  return static_cast<int32_t>(now - target) >= 0;
}

void emitJson(const char *json) {
  const size_t length = strlen(json);
  const size_t frameLength = length + 1;
  const size_t queued = usbTxHead >= usbTxTail
      ? usbTxHead - usbTxTail
      : USB_TX_RING_SIZE - usbTxTail + usbTxHead;
  const size_t free = USB_TX_RING_SIZE - 1 - queued;
  if (frameLength > free) return;
  for (size_t i = 0; i < length; ++i) {
    usbTxRing[usbTxHead] = json[i];
    usbTxHead = (usbTxHead + 1) % USB_TX_RING_SIZE;
  }
  usbTxRing[usbTxHead] = '\n';
  usbTxHead = (usbTxHead + 1) % USB_TX_RING_SIZE;
}

void flushUsbTx() {
  // Avoid queuing stale samples while no desktop browser has opened CDC.
  if (!Serial.dtr()) {
    usbTxHead = 0;
    usbTxTail = 0;
    return;
  }
  const int writable = Serial.availableForWrite();
  if (writable <= 0 || usbTxHead == usbTxTail) return;
  const size_t contiguous = usbTxHead > usbTxTail
      ? usbTxHead - usbTxTail
      : USB_TX_RING_SIZE - usbTxTail;
  const size_t available = static_cast<size_t>(writable);
  const size_t chunk = available < contiguous ? available : contiguous;
  const size_t written = Serial.write(
      reinterpret_cast<const uint8_t *>(usbTxRing + usbTxTail), chunk);
  usbTxTail = (usbTxTail + written) % USB_TX_RING_SIZE;
}

void emitError(const char *message) {
  char line[TX_BUFFER_SIZE];
  snprintf(line, sizeof(line), "{\"type\":\"error\",\"message\":\"%s\"}", message);
  emitJson(line);
}

void emitAck(const char *command, bool ok, const char *message = nullptr) {
  char line[TX_BUFFER_SIZE];
  if (message != nullptr) {
    snprintf(line, sizeof(line),
             "{\"type\":\"ack\",\"cmd\":\"%s\",\"ok\":%s,\"message\":\"%s\",\"driver_armed\":%s,\"moving\":%s,\"remaining_steps\":%lu}",
             command, ok ? "true" : "false", message, driverArmed ? "true" : "false",
             moving ? "true" : "false", static_cast<unsigned long>(remainingSteps));
  } else {
    snprintf(line, sizeof(line),
             "{\"type\":\"ack\",\"cmd\":\"%s\",\"ok\":%s,\"driver_armed\":%s,\"moving\":%s,\"remaining_steps\":%lu}",
             command, ok ? "true" : "false", driverArmed ? "true" : "false",
             moving ? "true" : "false", static_cast<unsigned long>(remainingSteps));
  }
  emitJson(line);
}

void emitSample(bool leftNew, bool rightNew) {
  char line[TX_BUFFER_SIZE];
  const uint32_t now = millis();
  const uint32_t leftAge = haveLeftSample ? now - leftSampleMs : 999999UL;
  const uint32_t rightAge = haveRightSample ? now - rightSampleMs : 999999UL;
  ++sampleSequence;
  snprintf(line, sizeof(line),
           "{\"type\":\"sample\",\"seq\":%lu,\"t_ms\":%lu,\"left_t_ms\":%lu,\"right_t_ms\":%lu,\"left_new\":%s,\"right_new\":%s,\"left_age_ms\":%lu,\"right_age_ms\":%lu,\"left_raw\":%ld,\"right_raw\":%ld,\"encoder_ok\":%s,\"position_valid\":%s,\"encoder_raw\":%u,\"encoder_delta_counts\":%ld,\"driver_armed\":%s,\"moving\":%s,\"remaining_steps\":%lu}",
           static_cast<unsigned long>(sampleSequence), static_cast<unsigned long>(now),
           static_cast<unsigned long>(leftSampleMs), static_cast<unsigned long>(rightSampleMs),
           leftNew ? "true" : "false", rightNew ? "true" : "false",
           static_cast<unsigned long>(leftAge), static_cast<unsigned long>(rightAge),
           static_cast<long>(leftRaw), static_cast<long>(rightRaw),
           encoderOk ? "true" : "false", encoderPositionValid ? "true" : "false",
           static_cast<unsigned int>(encoderRaw), static_cast<long>(encoderDeltaCounts),
           driverArmed ? "true" : "false", moving ? "true" : "false",
           static_cast<unsigned long>(remainingSteps));
  emitJson(line);
}

void emitHello() {
  emitJson("{\"type\":\"hello\",\"protocol\":\"fdm-loadrig\",\"protocol_version\":1,\"firmware_version\":\"0.1.0\",\"mcu\":\"STM32F401CCU6\",\"max_steps_per_move\":2000,\"max_step_rate_sps\":300,\"max_move_duration_ms\":5000,\"hx711_gain\":128}");
}

bool readHx711(uint8_t dataPin, uint8_t clockPin, int32_t &result) {
  if (digitalRead(dataPin) != LOW) return false;

  uint32_t value = 0;
  for (uint8_t bit = 0; bit < 24; ++bit) {
    digitalWrite(clockPin, HIGH);
    delayMicroseconds(HX711_SCK_HIGH_US);
    value = (value << 1) | (digitalRead(dataPin) == HIGH ? 1UL : 0UL);
    digitalWrite(clockPin, LOW);
    delayMicroseconds(1);
  }

  // The 25th pulse selects channel A at gain 128 for the next conversion.
  digitalWrite(clockPin, HIGH);
  delayMicroseconds(HX711_SCK_HIGH_US);
  digitalWrite(clockPin, LOW);

  if ((value & 0x00800000UL) != 0) value |= 0xFF000000UL;
  result = static_cast<int32_t>(value);
  return true;
}

bool readAs5600(uint16_t &angle) {
  Wire.beginTransmission(AS5600_ADDRESS);
  Wire.write(AS5600_ANGLE_REGISTER);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(AS5600_ADDRESS, static_cast<uint8_t>(2)) != 2) return false;
  const uint16_t high = static_cast<uint16_t>(Wire.read());
  const uint16_t low = static_cast<uint16_t>(Wire.read());
  angle = static_cast<uint16_t>(((high << 8) | low) & 0x0FFF);
  return true;
}

void pollSensors() {
  bool leftNew = false;
  bool rightNew = false;
  int32_t value = 0;
  const uint32_t nowMs = millis();

  if (readHx711(HX_L_DT, HX_L_SCK, value)) {
    leftRaw = value;
    leftSampleMs = nowMs;
    haveLeftSample = true;
    leftNew = true;
  }
  if (readHx711(HX_R_DT, HX_R_SCK, value)) {
    rightRaw = value;
    rightSampleMs = nowMs;
    haveRightSample = true;
    rightNew = true;
  }

  if (static_cast<uint32_t>(nowMs - lastEncoderPollMs) >= ENCODER_POLL_MS) {
    lastEncoderPollMs = nowMs;
    uint16_t angle = 0;
    if (!readAs5600(angle)) {
      encoderOk = false;
      encoderPositionValid = false;
      encoderSeeded = false;
    } else {
      encoderOk = true;
      encoderRaw = angle;
      if (!encoderSeeded) {
        previousEncoderRaw = angle;
        encoderSeeded = true;
        if (!encoderSeenOnce) {
          encoderPositionValid = true;
          encoderDeltaCounts = 0;
          encoderSeenOnce = true;
        }
      } else {
        int16_t delta = static_cast<int16_t>(angle) - static_cast<int16_t>(previousEncoderRaw);
        if (delta > 2048) delta -= 4096;
        if (delta < -2048) delta += 4096;
        encoderDeltaCounts += static_cast<int32_t>(delta);
        previousEncoderRaw = angle;
      }
    }
  }

  const bool heartbeatDue = static_cast<uint32_t>(nowMs - lastSampleEmitMs) >= SAMPLE_HEARTBEAT_MS;
  if (leftNew || rightNew || heartbeatDue) {
    emitSample(leftNew, rightNew);
    lastSampleEmitMs = nowMs;
  }
}

void haltMotion() {
  if (stepPinHigh) digitalWrite(TMC_STEP, LOW);
  stepPinHigh = false;
  moving = false;
  remainingSteps = 0;
}

void updateMotion() {
  if (!moving) return;
  const uint32_t now = micros();
  if (stepPinHigh) {
    if (static_cast<uint32_t>(now - stepHighAtUs) >= STEP_PULSE_US) {
      digitalWrite(TMC_STEP, LOW);
      stepPinHigh = false;
      if (remainingSteps > 0) --remainingSteps;
      if (remainingSteps == 0) moving = false;
    }
    return;
  }
  if (remainingSteps > 0 && timeReached(now, nextStepUs)) {
    digitalWrite(TMC_STEP, HIGH);
    stepPinHigh = true;
    stepHighAtUs = now;
    nextStepUs = now + stepIntervalUs;
  }
}

void pollStopButton() {
  const bool reading = digitalRead(STOP_BUTTON);
  const uint32_t now = millis();
  if (reading != buttonLastReading) {
    buttonLastReading = reading;
    buttonChangedAtMs = now;
  }
  if (static_cast<uint32_t>(now - buttonChangedAtMs) < 30) return;
  if (reading != buttonStableState) {
    buttonStableState = reading;
    if (buttonStableState == LOW && moving) {
      haltMotion();  // Keep the driver enabled to retain holding torque.
      emitJson("{\"type\":\"event\",\"event\":\"button_stop\",\"driver_armed\":true}");
    }
  }
}

bool getStringField(const char *json, const char *key, char *out, size_t outSize) {
  char needle[32];
  snprintf(needle, sizeof(needle), "\"%s\"", key);
  const char *cursor = strstr(json, needle);
  if (cursor == nullptr) return false;
  cursor = strchr(cursor + strlen(needle), ':');
  if (cursor == nullptr) return false;
  ++cursor;
  while (isspace(static_cast<unsigned char>(*cursor))) ++cursor;
  if (*cursor != '"') return false;
  ++cursor;
  size_t length = 0;
  while (*cursor != '\0' && *cursor != '"') {
    if (*cursor == '\\' || length + 1 >= outSize) return false;
    out[length++] = *cursor++;
  }
  if (*cursor != '"') return false;
  out[length] = '\0';
  return true;
}

bool getIntegerField(const char *json, const char *key, long &value) {
  char needle[32];
  snprintf(needle, sizeof(needle), "\"%s\"", key);
  const char *cursor = strstr(json, needle);
  if (cursor == nullptr) return false;
  cursor = strchr(cursor + strlen(needle), ':');
  if (cursor == nullptr) return false;
  ++cursor;
  while (isspace(static_cast<unsigned char>(*cursor))) ++cursor;
  errno = 0;
  char *end = nullptr;
  const long long parsed = strtoll(cursor, &end, 10);
  if (end == cursor || errno == ERANGE || parsed < LONG_MIN || parsed > LONG_MAX) return false;
  if (*end != ',' && *end != '}' && !isspace(static_cast<unsigned char>(*end))) return false;
  value = static_cast<long>(parsed);
  return true;
}

void processCommand(const char *json) {
  char command[24];
  if (!getStringField(json, "cmd", command, sizeof(command))) {
    emitError("missing or invalid cmd");
    return;
  }

  if (strcmp(command, "status") == 0) {
    emitAck(command, true);
    return;
  }
  if (strcmp(command, "arm") == 0) {
    if (moving) {
      emitAck(command, false, "stop motion before arming");
      return;
    }
    digitalWrite(TMC_EN, LOW);
    driverArmed = true;
    emitAck(command, true);
    return;
  }
  if (strcmp(command, "disarm") == 0) {
    haltMotion();
    digitalWrite(TMC_EN, HIGH);
    driverArmed = false;
    emitAck(command, true, "driver disabled; holding torque is released");
    return;
  }
  if (strcmp(command, "stop") == 0) {
    haltMotion();
    emitAck(command, true, "step pulses stopped; driver remains enabled");
    return;
  }
  if (strcmp(command, "zero_encoder") == 0) {
    if (moving || !encoderOk || !encoderSeeded) {
      emitAck(command, false, "encoder must be readable and motion stopped");
      return;
    }
    encoderDeltaCounts = 0;
    encoderPositionValid = true;
    emitAck(command, true, "relative encoder position set to zero");
    return;
  }
  if (strcmp(command, "move") == 0) {
    long steps = 0;
    long rate = 0;
    if (!getIntegerField(json, "steps", steps) || !getIntegerField(json, "rate_sps", rate)) {
      emitAck(command, false, "steps and rate_sps must be integers");
      return;
    }
    if (!driverArmed) {
      emitAck(command, false, "arm the driver before moving");
      return;
    }
    if (moving) {
      emitAck(command, false, "another move is active");
      return;
    }
    if (steps < -MAX_MOVE_STEPS || steps > MAX_MOVE_STEPS) {
      emitAck(command, false, "move must be between 1 and 2000 steps in magnitude");
      return;
    }
    if (steps == 0) {
      emitAck(command, false, "move steps cannot be zero");
      return;
    }
    if (rate < 5 || rate > MAX_STEP_RATE_SPS) {
      emitAck(command, false, "rate_sps must be between 5 and 300");
      return;
    }
    if (static_cast<long long>(labs(steps)) * 1000LL >
        static_cast<long long>(rate) * MAX_MOVE_DURATION_MS) {
      emitAck(command, false, "move duration must not exceed 5000 ms");
      return;
    }
    digitalWrite(TMC_DIR, steps > 0 ? HIGH : LOW);
    delayMicroseconds(5);  // DIR setup before first STEP edge.
    remainingSteps = static_cast<uint32_t>(steps < 0 ? -steps : steps);
    stepIntervalUs = 1000000UL / static_cast<uint32_t>(rate);
    nextStepUs = micros() + 10;
    moving = true;
    emitAck(command, true);
    return;
  }

  emitAck(command, false, "unknown command");
}

void readUsbCommands() {
  while (Serial.available() > 0) {
    const char value = static_cast<char>(Serial.read());
    if (value == '\n') {
      if (discardCommand) {
        emitError("command line too long");
      } else if (commandLength > 0) {
        commandBuffer[commandLength] = '\0';
        processCommand(commandBuffer);
      }
      commandLength = 0;
      discardCommand = false;
      continue;
    }
    if (value == '\r') continue;
    if (discardCommand) continue;
    if (commandLength + 1 >= sizeof(commandBuffer)) {
      discardCommand = true;
      continue;
    }
    commandBuffer[commandLength++] = value;
  }
}

void setup() {
  // Set the EN output latch before making it an output: high disables the driver.
  digitalWrite(TMC_EN, HIGH);
  pinMode(TMC_EN, OUTPUT);
  driverArmed = false;
  pinMode(TMC_STEP, OUTPUT);
  digitalWrite(TMC_STEP, LOW);
  pinMode(TMC_DIR, OUTPUT);
  digitalWrite(TMC_DIR, LOW);

  pinMode(HX_L_DT, INPUT);
  pinMode(HX_L_SCK, OUTPUT);
  digitalWrite(HX_L_SCK, LOW);
  pinMode(HX_R_DT, INPUT);
  pinMode(HX_R_SCK, OUTPUT);
  digitalWrite(HX_R_SCK, LOW);
  pinMode(STOP_BUTTON, INPUT_PULLUP);

  Serial.begin(115200);  // USB CDC; baud value is host-tool convention only.
  Wire.setSCL(AS5600_SCL);
  Wire.setSDA(AS5600_SDA);
  Wire.begin();
  Wire.setClock(100000);

  emitHello();
  lastHelloMs = millis();
}

void loop() {
  readUsbCommands();
  pollStopButton();
  updateMotion();
  pollSensors();
  const uint32_t nowMs = millis();
  if (static_cast<uint32_t>(nowMs - lastHelloMs) >= HELLO_REPEAT_MS) {
    lastHelloMs = nowMs;
    emitHello();  // A browser may open USB CDC after the firmware starts.
  }
  flushUsbTx();
}
