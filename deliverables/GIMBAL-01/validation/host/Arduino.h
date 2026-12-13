#pragma once
#include <stdint.h>
#include <math.h>
#include <stdio.h>
#include <assert.h>
#define PI 3.14159265358979323846f
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define INPUT 2
#define INPUT_PULLDOWN 3
#define constrain(x,l,h) ((x)<(l)?(l):((x)>(h)?(h):(x)))

namespace sim {
  uint32_t us=0, deadline=0;
  bool held=false, fault=false, enabled=false, corrupt=false, jam=false;
  int command=-1, rises=0;
  float angle=.1f;
  uint16_t diag=0x0100;
}
void pinMode(int,int) {}
int digitalRead(int pin) {
  if (pin==32) return sim::held && (!sim::deadline || sim::us<sim::deadline);
  if (pin==33) return !sim::fault;
  return 0;
}
void digitalWrite(int pin,int v) {
  if (pin==27) {
    if (v && !sim::enabled) sim::rises++;
    sim::enabled=v;
  }
}
uint32_t millis(){ return sim::us/1000; }
uint32_t micros(){ return sim::us; }
void delay(uint32_t ms){ sim::us+=ms*1000; }
void delayMicroseconds(uint32_t us){ sim::us+=us; }

struct MockSerial {
  void begin(int) {}
  int available(){ return sim::command!=-1; }
  int read(){ int c=sim::command;sim::command=-1;return c; }
  void println(const char*) {}
  void printf(const char*,...) {}
} Serial;
