#include "Arduino.h"
#include "Wire.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <string>

uint64_t clockUs=0;
int pinValues[32]={}, risingSteps=0, irqMasked=0, hxBits=0, hxPulses=0;
uint32_t hxWord=0;
bool simulateHx=false;
FakeSerial Serial;
FakeWire Wire;
#include "../src/main.cpp"

struct SimAdc {
  int data, clock;
  int32_t raw=0;
  bool ready=false, stuckLow=false;
  unsigned pulses=0, conversions=0;
  uint64_t highAt=0;
};
SimAdc adc[2]={{PB8,PB9},{PB13,PB14}};

int readSim(int pin) {
  for (auto& a : adc) {
    if (pin != a.data) continue;
    if (!a.ready) return HIGH;
    if (a.pulses>=25) return a.stuckLow ? LOW : HIGH;
    if (pinValues[a.clock]==HIGH && a.pulses>0)
      return (static_cast<uint32_t>(a.raw)>>(24-a.pulses))&1u;
    return LOW;
  }
  return -1;
}

void watchWrite(int pin, int previous, int value) {
  assert(pin!=PB0 || value==HIGH);
  assert(pin!=PB15 || value==LOW);
  for (auto& a : adc) {
    if (pin!=a.clock) continue;
    if (value==HIGH) {
      assert(previous==LOW && irqMasked && a.ready && a.pulses<25);
      ++a.pulses;
      a.highAt=clockUs;
    } else if (previous==HIGH && a.pulses>0) {
      assert(irqMasked && clockUs-a.highAt==1);
      if (a.pulses==25) ++a.conversions;
    }
  }
}

void safeLoop() {
  loop();
  assert(pinValues[PB0]==HIGH && pinValues[PB15]==LOW && !risingSteps && !irqMasked);
  assert(pinValues[PB9]==LOW && pinValues[PB14]==LOW);
}
void step(uint32_t ms) { clockUs+=uint64_t{ms}*1000u; safeLoop(); }
void present(int side, int32_t raw) {
  adc[side].ready=true; adc[side].pulses=0; adc[side].raw=raw;
}
void drain() {
  for (unsigned attempt=0; txHead!=txTail && attempt<TxSize; ++attempt) flushTx();
  assert(txHead==txTail);
}
void emit() { std::cout << Serial.tx; Serial.tx.clear(); }

void boot() {
  for (auto& pin:pinValues) pin=HIGH;
  readOverride=readSim;
  observePinWrite=watchWrite;
  setup();
  // NC switch clear after hardware initialization; initially unreferenced.
  pinValues[PB1]=LOW;
  safeLoop();
  assert(!opened && !encoderReferenced);
}

int stress(uint32_t seed) {
  boot();
  Serial.connected=true; step(100); drain();
  assert(!left.seen && !right.seen && Serial.tx.find("\"left_valid\":false")!=std::string::npos);
  for (unsigned i=0;i<5;++i) {
    present(0,100); present(1,-100); step(100);
    if(i<2) assert(!left.seen && !right.seen);
  }
  assert(left.seen && right.seen && left.raw==100 && right.raw==-100 && adc[0].conversions==5);
  adc[0].ready=false; adc[1].ready=false;
  step(HxStaleMs+100); drain();
  assert(Serial.tx.rfind("\"right_valid\":false") > Serial.tx.rfind("\"right_valid\":true"));
  present(0,500); adc[0].stuckLow=true; step(100);
  assert(left.fault && left.faults==1 && !left.seen);
  step(100); assert(left.faults==1);
  adc[0].ready=false; adc[0].stuckLow=false; step(100); assert(!left.fault);
  present(0,510); step(300); assert(!left.seen);
  present(0,520); step(100); assert(left.seen && left.raw==520);
  for (unsigned fault=0; fault<4; ++fault) {
    Serial.rx+="ZERO 1\n"; step(20); assert(encoderReferenced);
    if(fault==0) Wire.fail=true;
    if(fault==1) Wire.shortRead=true;
    if(fault==2) Wire.emptyRead=true;
    if(fault==3) Wire.status=0x10;
    step(20); assert(!encoderReferenced && !encoderFieldOk);
    Serial.rx+="ZERO 2\n"; step(20); assert(!encoderReferenced);
    Wire.fail=Wire.shortRead=Wire.emptyRead=false; Wire.status=0x20;
    step(20); assert(encoderFieldOk && !encoderReferenced);
  }
  drain(); emit();
  Serial.budget=0;
  const auto losses=drops;
  for(unsigned i=0;i<80;++i) step(100);
  assert(drops>losses && Serial.tx.empty());
  Serial.budget=127; Serial.maxWrite=3;
  drain(); step(100); drain(); emit();
  // Reopen while a frame is partially sent and a command is partially received.
  Serial.maxWrite=11;
  Serial.rx="ZE"; step(100);
  assert(txHead!=txTail && cmdLength==2);
  emit(); std::cout << "@cut\n";  // receiver discards this partial frame at USB close
  Serial.connected=false; step(100);
  assert(txHead==txTail && !cmdLength && !encoderReferenced);
  Serial.connected=true; Serial.rx="RO 7\nSTATUS 42\n";
  step(100); drain();
  assert(Serial.tx.rfind("{\"type\":\"hello\"",0)==0 && !encoderReferenced);
  emit();

  // Repeatable interleaving: fragmented/overlong commands, partial or blocked TX,
  // GPIO chatter, independent ADC updates, encoder errors and millis rollover.
  clockUs=uint64_t{UINT32_MAX-50u}*1000u;
  std::cout << "@phase\n";
  const auto random=[&seed]() { seed ^= seed<<13; seed ^= seed>>17; seed ^= seed<<5; return seed; };
  for(unsigned i=0;i<12000;++i) {
    const auto v=random();
    Serial.budget=(v&15u)==0 ? 0 : 127;
    Serial.maxWrite=v%128;
    Wire.fail=(v%23)==0;
    Wire.angle=static_cast<uint16_t>((Wire.angle+5u)%4096u);
    pinValues[PB1]=(v&31u)==0?HIGH:LOW;
    if(v&64u) present(0,static_cast<int32_t>(v%10001u)-5000);
    if(v&128u) present(1,static_cast<int32_t>(v%10001u)-5000);
    if(v%101==0 && Serial.rx.empty())
      Serial.rx="ARM 8\nMOVE 9\nSTOP 10\n"+std::string(400,'x')+"\nZERO 3\nSTATUS 4\n";
    const auto pending=Serial.rx.size();
    step(v%17u+1u);
    assert(pending-Serial.rx.size()<=32);
    if(i%128==0) emit();
  }
  Serial.budget=Serial.maxWrite=127;
  drain(); emit();
  assert(formatFaults==0);
  std::cerr << "12000 randomized firmware loops passed; safe output writes, 25 ADC clocks, bounded USB input.\n";
  return 0;
}

// A deterministic virtual fixture driven by a test runner. Real application
// firmware handles every sample and every browser command; input voltages,
// I2C, USB, and time are still mocks. Never use the output as lab data.
void interactive() {
  boot();
  for(std::string line; std::getline(std::cin,line);) {
    std::istringstream input(line);
    std::string action;
    input>>action;
    if(action=="open") { Serial.connected=true; safeLoop(); }
    else if(action=="close") { Serial.connected=false; safeLoop(); }
    else if(action=="cmd") { std::string cmd; std::getline(input,cmd); Serial.rx+=cmd.substr(1)+"\n"; step(20); }
    else if(action=="sample") {
      int32_t l,r; unsigned a;
      if(!(input>>l>>r>>a) || a>4095) std::abort();
      present(0,l); present(1,r); Wire.angle=static_cast<uint16_t>(a); step(100);
    } else if(action=="endstop") {
      unsigned open;
      if(!(input>>open) || open>1) std::abort();
      pinValues[PB1]=open ? HIGH : LOW; step(30);
    } else if(action=="bad-encoder") {
      unsigned bad;
      if(!(input>>bad) || bad>1) std::abort();
      Wire.fail=bad!=0; step(100);
    } else std::abort();
    drain(); emit();
    std::cout << "@end\n" << std::flush;
  }
}
int main(int argc, char** argv) {
  if(argc==2 && std::string(argv[1])=="interactive") { interactive(); return 0; }
  const auto seed=argc==2?std::strtoul(argv[1],nullptr,10):0xB01u;
  assert(seed && seed<=UINT32_MAX);
  return stress(static_cast<uint32_t>(seed));
}
