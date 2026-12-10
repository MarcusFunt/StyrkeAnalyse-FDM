#include "Arduino.h"
#include "Wire.h"
#include <cassert>
#include <cstdio>
uint64_t clockUs=0;
int pinValues[32]={}, risingSteps=0, irqMasked=0, hxBits=0, hxPulses=0;
uint32_t hxWord=0;
bool simulateHx=false;
FakeSerial Serial;
FakeWire Wire;
#include "../src/main.cpp"

void flush() { while (txTail!=txHead) flushTx(); }
int main() {
  for (auto &pin: pinValues) pin=HIGH;
  setup();
  assert(DriverEn==PB0 && pinValues[PB0]==HIGH && pinValues[PB15]==LOW);
  Serial.connected=true;
  loop();
  flush();
  assert(Serial.tx.find("\"motion_enabled\":false")!=std::string::npos);
  std::fputs(Serial.tx.c_str(),stdout);
  Serial.tx.clear();
  Serial.rx="ARM 8\nMOVE 9\nSTOP 10\n";
  pinValues[PB12]=LOW;
  clockUs=200000;
  loop();
  flush();
  assert(stopLatched && pinValues[PB0]==HIGH && risingSteps==0);
  assert(Serial.tx.find("\"reason\":\"sensor_only_no_motion\"")!=std::string::npos);
  std::fputs(Serial.tx.c_str(),stdout);
  Serial.tx.clear();

  // NC wiring: clearing the input is not a home; an open wire reports the
  // same raw level as a tripped switch; debounce and edge count are explicit.
  assert(LowerEndstop == PB1 && lowerEndstopOpen);
  pinValues[PB1] = LOW;
  loop();
  assert(!lowerEndstopOpen && lowerEndstopEdges==1);
  pinValues[PB1] = HIGH;
  loop();
  assert(lowerEndstopOpen && lowerEndstopEdges==2 && risingSteps==0);
  flush();
  std::fputs(Serial.tx.c_str(),stdout);
  Serial.tx.clear();

  simulateHx=true;
  hxPulses=hxBits=0;
  clockUs=250000;
  assert(!readHx(left) && hxPulses==25 && !irqMasked);
  hxPulses=hxBits=0;
  hxWord=0x80f000;
  clockUs=500000;
  assert(readHx(left) && left.raw==-8327168 && hxPulses==25 && pinValues[PB9]==LOW && !irqMasked);
  left.raw=-8388608;
  simulateHx=false;
  Wire.angle=4093;
  pollEncoder();
  Serial.rx="ZERO 12\n";
  loop();
  assert(encoderReferenced && encoderReference==1);
  Wire.angle=5;
  clockUs+=20000;
  pollEncoder();
  assert(encoderDelta==8 && encoderReferenced);
  Wire.status=0x30;
  clockUs+=20000;
  pollEncoder();
  assert(!encoderReferenced && !encoderFieldOk);
  Wire.status=0x20;
  clockUs+=20000;
  pollEncoder();
  assert(encoderFieldOk && !encoderReferenced);
  Serial.rx="ZERO 13\n";
  loop();
  assert(encoderReferenced);
  clockUs+=150000;
  pollEncoder();
  assert(!encoderReferenced);
  flush();
  std::fputs(Serial.tx.c_str(),stdout);
  Serial.tx.clear();

  // Worst-width protocol payload must remain parseable after 127-byte chunks.
  clockUs=uint64_t{4294967295u}*1000u;
  sequence=4294967294u;
  left.index=right.index=left.faults=right.faults=drops=4294967295u;
  left.seen=right.seen=true;
  left.sampledAt=right.sampledAt=encoderAt=4294967280u;
  right.raw=8388607;
  encoderDelta=INT32_MIN; encoderReference=4294967295u;
  sample(true,true);
  flush();
  assert(formatFaults==0 && risingSteps==0 && pinValues[PB0]==HIGH);
  std::fputs(Serial.tx.c_str(),stdout);
}
