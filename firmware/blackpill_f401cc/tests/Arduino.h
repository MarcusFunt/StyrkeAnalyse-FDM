#pragma once
#include <cstddef>
#include <cstdint>
#include <string>
using std::size_t;
enum {LOW,HIGH,OUTPUT,INPUT,INPUT_PULLUP,INPUT_PULLDOWN};
enum {PB0,PB1,PB8,PB9,PB13,PB14,PB6,PB7,PB15,PA1,PA6,PB12};
extern uint64_t clockUs;
extern int pinValues[32], risingSteps, irqMasked, hxBits, hxPulses;
extern uint32_t hxWord;
extern bool simulateHx;
inline int (*readOverride)(int) = nullptr;  // -1 falls through to the normal pin.
inline void (*observePinWrite)(int, int, int) = nullptr;
inline uint32_t millis(){return static_cast<uint32_t>(clockUs/1000);}
inline uint32_t micros(){return static_cast<uint32_t>(clockUs);}
inline void delayMicroseconds(uint32_t n){clockUs+=n;}
inline uint32_t __get_PRIMASK(){return irqMasked;}
inline void __disable_irq(){irqMasked=1;}
inline void __set_PRIMASK(uint32_t mask){irqMasked=mask;}
inline uint32_t HAL_GetUIDw0(){return 1;}
inline uint32_t HAL_GetUIDw1(){return 2;}
inline uint32_t HAL_GetUIDw2(){return 3;}
inline int digitalRead(int pin){
 if(readOverride) { const int result=readOverride(pin); if(result>=0) return result; }
 if(simulateHx && pin==PB8) {
   if(hxPulses>=25) return HIGH;
   if(pinValues[PB9]==HIGH && hxBits<24) return (hxWord>>(23-hxBits++))&1;
   return LOW;
 }
 return pinValues[pin];
}
inline void digitalWrite(int pin,int v){
 if(observePinWrite) observePinWrite(pin,pinValues[pin],v);
 if(pin==PB15 && v==HIGH && pinValues[pin]!=HIGH)++risingSteps;
 if(simulateHx && pin==PB9 && v==HIGH && pinValues[pin]!=HIGH) ++hxPulses;
 pinValues[pin]=v;
}
inline void pinMode(int pin,int mode){if(mode==INPUT_PULLDOWN)pinValues[pin]=LOW; if(mode==INPUT_PULLUP)pinValues[pin]=HIGH;}
struct FakeSerial {
 std::string tx, rx;
 int budget=127;
 size_t maxWrite=127;
 bool connected=false;
 bool dtr(){return connected;}
 int availableForWrite(){return budget;}
 size_t write(const uint8_t* b,size_t n){n=n<maxWrite?n:maxWrite;tx.append(reinterpret_cast<const char*>(b),n);return n;}
 int available(){return static_cast<int>(rx.size());}
 int read(){unsigned char c=rx.front();rx.erase(0,1);return c;}
 void begin(int){}
};
extern FakeSerial Serial;
