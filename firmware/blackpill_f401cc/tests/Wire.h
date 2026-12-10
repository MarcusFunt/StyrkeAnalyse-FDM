#pragma once
#include <cstdint>
struct FakeWire {
 bool fail=false;
 uint8_t status=0x20, reg=0;
 uint16_t angle=0;
 unsigned n=0;
 void beginTransmission(uint8_t){}
 void write(uint8_t r){reg=r;}
 int endTransmission(bool){return fail?3:0;}
 int requestFrom(uint8_t,uint8_t count){n=0;return count;}
 int read(){if(reg==0x0B)return status;return n++==0?angle>>8:angle&255;}
 void setSCL(uint8_t){}
 void setSDA(uint8_t){}
 void begin(){}
 void setClock(int){}
};
extern FakeWire Wire;
