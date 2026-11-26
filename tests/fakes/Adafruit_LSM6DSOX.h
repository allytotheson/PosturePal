#pragma once
#include "Wire.h"
enum { LSM6DS_ACCEL_RANGE_8_G=3,LSM6DS_GYRO_RANGE_1000_DPS=8,LSM6DS_RATE_104_HZ=4 };
struct Adafruit_LSM6DSOX {
  bool begin_I2C(uint8_t,TwoWire* wire) {wire->begin();return true;}
  void setAccelRange(int value) {Wire.sensorRegs[Wire.channel][0x10]=uint8_t(value<<2);}
  void setGyroRange(int value) {Wire.sensorRegs[Wire.channel][0x11]=uint8_t(value); }
  void setAccelDataRate(int) {Wire.sensorRegs[Wire.channel][0x10]|=0x40;}
  void setGyroDataRate(int) {Wire.sensorRegs[Wire.channel][0x11]|=0x40;}
};
