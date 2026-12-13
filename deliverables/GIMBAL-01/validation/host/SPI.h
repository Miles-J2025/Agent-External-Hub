#pragma once
#define MSBFIRST 1
#define SPI_MODE1 1
struct SPISettings { SPISettings(int,int,int){} };
struct SPIClass {
  uint16_t prev=0;
  void begin(int,int,int,int) {}
  void beginTransaction(SPISettings) {}
  void endTransaction() {}
  uint16_t transfer16(uint16_t cmd) {
    assert(!__builtin_parity(cmd));
    uint16_t w=0;
    if(prev==0x3ffd) w=sim::diag;
    if(prev==0x3fff) w=uint16_t(lroundf((2*PI+sim::angle)*16384/(2*PI)))&0x3fff;
    prev=cmd&0x3fff;
    if(__builtin_parity(w)) w|=0x8000;
    return sim::corrupt ? w^1 : w;
  }
} SPI;
