#include "Arduino.h"
#include "Wire.h"
#include <cassert>
#include <cmath>
#include <iostream>
#include <string>
uint64_t clockUs=0;
int pinValues[32]={}, risingSteps=0, irqMasked=0, hxBits=0, hxPulses=0;
uint32_t hxWord=0;
bool simulateHx=false;
FakeSerial Serial;
FakeWire Wire;
#include "../src/main.cpp"

int rotor=0, slip=0, pulsesPerTurn=3200, encoderDirection=1;
uint64_t priorStep=0, highAt=0;
void observe(int pin,int old,int level) {
  if(pin==PB15 && level==HIGH) {
    assert(pinValues[PB0]==LOW && pinValues[PB12]==HIGH && pinValues[PB1]==LOW && Serial.connected);
    assert(!priorStep || clockUs-priorStep>=10000);
    priorStep=highAt=clockUs;
    const int direction=pinValues[PA1]==HIGH ? 1 : -1;
    if(slip>0) --slip;
    else rotor+=direction;
    const int absolute=4090+static_cast<int>(std::lround(4096.0*encoderDirection*rotor/pulsesPerTurn));
    Wire.angle=static_cast<uint16_t>((absolute%4096+4096)%4096);
  }
  if(pin==PB15 && old==HIGH && level==LOW) assert(clockUs-highAt>=5);
}
void tick(unsigned ms) {
  for(unsigned i=0;i<ms;++i) {
    clockUs+=1000; loop();
    assert(pinValues[PB15]==LOW);
  }
}
void send(const std::string& line) { Serial.rx+=line+"\n"; tick(2); }
void off() { assert(pinValues[PB0]==HIGH && pinValues[PB15]==LOW); }
void arm() { send("BCONFIG 1 200 16 1 8"); send("BARM 2"); }
int main(int argc,char** argv) {
  assert(argc==2);
  const std::string scenario=argv[1];
  observePinWrite=observe; Wire.angle=4090;
  if(scenario=="watchdog") IWatchdog.reset=true;
  setup(); off();
  pinValues[PB1]=LOW; Serial.connected=true; tick(65);
  assert(Serial.tx.find("fdm-loadrig-bench")!=std::string::npos);
  if(scenario=="hello") {
    off(); assert(!risingSteps);
    std::cout << Serial.tx.substr(0,Serial.tx.find('\n')+1);
    return 0;
  }
  send("BJOG 1 16"); off(); assert(!risingSteps);
  if(scenario=="watchdog") {
    arm(); send("BJOG 4 24"); tick(500); off(); assert(!risingSteps);
    assert(Serial.tx.find("watchdog_reset")!=std::string::npos);
    return 0;
  }
  if(scenario=="inverted") {
    encoderDirection=-1;
    send("BCONFIG 1 200 16 -1 8"); send("BARM 2");
  } else arm();
  off();
  send("BJOG 3 129"); off(); assert(!risingSteps);
  send("BJOG 3 +16"); off(); assert(!risingSteps);  // exact grammar, no coercion
  if(scenario=="slip") slip=16;
  send(scenario=="reverse" ? "BJOG 4 -16" : scenario=="lease" ? "BJOG 4 128" : "BJOG 4 24");
  tick(95);
  assert(risingSteps>0);
  if(scenario=="stop") pinValues[PB12]=LOW;
  if(scenario=="endstop") pinValues[PB1]=HIGH;
  if(scenario=="usb") Serial.connected=false;
  if(scenario=="encoder") Wire.status=0x10;
  if(scenario=="timing") clockUs+=70000;
  if(scenario=="command-stop") send("BSTOP 7");
  if(scenario=="overlong") {Serial.rx+="BSTOP 777\r\n";tick(1); assert(pinValues[PB0]==LOW);}
  if(scenario=="stop" || scenario=="endstop" || scenario=="usb") {
    const int before=risingSteps; tick(1); off(); assert(risingSteps==before);
  }
  if(scenario=="lease") {
    tick(500); off();
    assert(risingSteps<128);
    assert(Serial.tx.find("keepalive_expired")!=std::string::npos);
    return 0;
  }
  if(scenario!="usb") {tick(140); send("BKEEP 5"); tick(180);}
  else { tick(50); Serial.connected=true; tick(20); }
  send("STATUS 8"); tick(20); off();
  if(scenario=="reverse") { assert(rotor==-16 && risingSteps==16); }
  else if(scenario=="normal" || scenario=="overlong" || scenario=="inverted") {assert(rotor==24 && risingSteps==24);}
  else {
    const auto* reason=scenario=="slip"?"MOTOR_POSITION_MISMATCH":
      scenario=="stop"?"stop_input":scenario=="endstop"?"lower_endstop":
      scenario=="command-stop"?"operator_stop":scenario=="usb"?"usb_lost":scenario=="timing"?"control_gap":"encoder_invalid";
    assert(Serial.tx.find(reason)!=std::string::npos);
    const int before=risingSteps;
    send("BARM 9"); send("BJOG 10 5"); tick(80); assert(risingSteps==before);
  }
  std::cout << scenario << ": " << risingSteps << " STEP edges, driver off\n";
}
