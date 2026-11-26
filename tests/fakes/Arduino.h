#pragma once
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <string>
extern uint32_t fakeUs;
constexpr uint8_t LOW=0,HIGH=1,OUTPUT=1;
struct FakeGpio { uint8_t mode[64]={},level[64]={}; uint32_t changed[64]={}; };
inline FakeGpio& fakeGpio() { static FakeGpio gpio;return gpio; }
inline void pinMode(uint8_t pin,uint8_t mode) {fakeGpio().mode[pin]=mode;}
inline void digitalWrite(uint8_t pin,uint8_t value) {fakeGpio().level[pin]=value;fakeGpio().changed[pin]=fakeUs;}
inline int digitalRead(uint8_t pin) {return fakeGpio().level[pin];}
inline void delay(uint32_t ms) {fakeUs+=ms*1000;}
inline uint32_t micros() { return fakeUs; }
inline uint32_t millis() { return fakeUs/1000; }
struct FakeSerial {
  bool connected=true; std::string input,output;
  uint32_t nextWriteDelayUs=0;
  void begin(unsigned long) {}
  explicit operator bool() const { return connected; }
  int available() const { return int(input.size()); }
  int read() { if(input.empty()) return -1; int c=input[0];input.erase(0,1);return c; }
  int availableForWrite() const { return connected?64:0; }
  size_t write(const uint8_t* p,size_t n) { fakeUs+=nextWriteDelayUs;nextWriteDelayUs=0;output.append(reinterpret_cast<const char*>(p),n);return n; }
};
extern FakeSerial Serial;
