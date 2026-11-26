#pragma once
#include "Arduino.h"
#include <cmath>
#include <vector>
struct TwoWire {
  uint8_t channel=0,addr=0,reg=0;
  uint8_t sensorRegs[3][256]={},motorRegs[256]={};
  bool sensorNack[3]={},freeze[3]={},motorNack=false,muxNack=false,shortRead=false;
  int readyOverride[3]={-1,-1,-1}; // Reproduce one missing data-ready source.
  double angle[3]={},gyroY[3]={},gyroBiasY[3]={};
  int16_t rawAccelX[3]={},rawGyroX[3]={}; // Nonzero overrides for range-fault tests.
  uint32_t lastSample[3]={};
  std::vector<uint8_t> tx,rx;size_t pos=0;
  TwoWire() { motorRegs[0]=0xe0; for(int i=0;i<3;i++)sensorRegs[i][15]=0x6c; }
  uint32_t clockHz=100000;
  uint32_t motorAccesses=0;
  bool requireMotorEnable=false;
  void begin() {clockHz=100000;}
  void setClock(uint32_t hz) {clockHz=hz;}
  void beginTransmission(uint8_t a) {addr=a;tx.clear();}
  size_t write(uint8_t v) {tx.push_back(v);return 1;}
  uint8_t endTransmission(bool=true) {
    if(addr==0x5a) ++motorAccesses;
    if(addr==0x70) {
      if(muxNack)return 2;
      for(int i=0;i<8;i++)if(tx[0]==(1<<i))channel=uint8_t(i);
      return 0;
    }
    // DRV is upstream; only the three 0x6A IMUs depend on mux selection.
    if(addr==0x5a) { if(motorNack)return 2;
      if(requireMotorEnable&&(fakeGpio().mode[5]!=OUTPUT||digitalRead(5)!=HIGH||fakeUs-fakeGpio().changed[5]<2000))return 2; }
    else if(addr!=0x6a||channel>=3||sensorNack[channel])return 2;
    reg=tx[0];
    if(tx.size()==2) {
      if(addr==0x5a)motorRegs[reg]=tx[1];else if(channel<3)sensorRegs[channel][reg]=tx[1];
    }
    return 0;
  }
  static void put(std::vector<uint8_t>& data,size_t index,double value) {
    uint16_t word=uint16_t(int16_t(std::round(value)));
    data[index]=uint8_t(word);data[index+1]=uint8_t(word>>8);
  }
  size_t requestFrom(uint8_t,size_t n,bool) {
    rx.assign(n,0);pos=0;
    if(addr==0x5a)for(size_t i=0;i<n;i++)rx[i]=motorRegs[uint8_t(reg+i)];
    else if(channel<3) {
      if(reg==0x1e&&n==1)rx[0]=readyOverride[channel]>=0?uint8_t(readyOverride[channel]):!freeze[channel]&&fakeUs/9615!=lastSample[channel]?3:0;
      else if(reg==0x22&&n==12) {
        lastSample[channel]=fakeUs/9615;
        double radians=angle[channel]*3.141592653589793/180;
        put(rx,2,(gyroY[channel]+gyroBiasY[channel])/0.035);
        put(rx,6,-std::sin(radians)/0.000244);
        put(rx,10,std::cos(radians)/0.000244);
        if(rawAccelX[channel])put(rx,6,rawAccelX[channel]);
        if(rawGyroX[channel])put(rx,0,rawGyroX[channel]);
      } else for(size_t i=0;i<n;i++)rx[i]=sensorRegs[channel][uint8_t(reg+i)];
    }
    if(shortRead&&n)rx.pop_back();
    return rx.size();
  }
  int available() {return int(rx.size()-pos);}
  int read() {return available()?rx[pos++]:-1;}
};
extern TwoWire Wire;
