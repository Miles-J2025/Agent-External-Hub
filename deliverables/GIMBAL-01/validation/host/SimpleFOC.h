#pragma once
// Host stubs. These do not implement or simulate a real controller, PWM or motor.
class Sensor {
 public:
  virtual float getSensorAngle()=0;
  void init(){ update(); }
  void update(){ getSensorAngle(); }
};
enum class Direction : int { CW=1,CCW=-1 };
enum class TorqueControlType { voltage };
enum class MotionControlType { torque };
enum class FOCMotorStatus { motor_uncalibrated };
struct BLDCDriver3PWM {
  float voltage_power_supply,voltage_limit,pwm_frequency;
  BLDCDriver3PWM(int,int,int){}
  int init(){ return 1; }
};
struct BLDCMotor {
  int pp;
  Sensor *sensor=nullptr;
  explicit BLDCMotor(int n):pp(n){}
  Direction sensor_direction=Direction::CW;
  FOCMotorStatus motor_status=FOCMotorStatus::motor_uncalibrated;
  TorqueControlType torque_controller;
  MotionControlType controller;
  float voltage_limit,voltage_sensor_align,zero_electric_angle;
  void linkDriver(BLDCDriver3PWM*){}
  void linkSensor(Sensor* s){ sensor=s; }
  void init(){}
  int initFOC(){ assert(!sim::enabled); return 1; }
  void enable(){}
  void disable(){}
  void setPhaseVoltage(float u, float d, float e){
    assert(fabsf(u)<=.35001f && d==0);
    if (sim::enabled && !sim::jam) sim::angle=.1f+(e-1.5f*PI)/pp;
  }
  void move(float v){ assert(fabsf(v)<=.20001f); }
  void loopFOC(){ sensor->update(); }
};
