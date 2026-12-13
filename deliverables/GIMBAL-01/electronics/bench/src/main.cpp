// GIMBAL-01 single bare motor bench. Never flash onto a fitted gimbal.
// ESP32-WROOM-32 + Mini v1.1 + AS5048A. EN is outside the library.
// The physical AND gate and DC disconnect remain necessary even if code stalls.
#include <Arduino.h>
#include <SPI.h>
#include <SimpleFOC.h>

#ifndef BENCH_DRIVE
#define BENCH_DRIVE 0
#endif

constexpr int CS = 21, REQUEST = 27, HELD = 32, FAULT_N = 33;
constexpr int PA = 25, PB = 26, PC = 14, POLES_PAIRS = 11;
constexpr float BUS = 12.0f, ALIGN_V = 0.35f, HOLD_V = 0.20f;
constexpr float RAD_PER_COUNT = 2.0f * PI / 16384.0f;

float wrap(float x) { return atan2f(sinf(x), cosf(x)); }
void off() { digitalWrite(REQUEST, LOW); }

class CheckedEncoder : public Sensor {
 public:
  bool good = false;
  uint16_t counts = 0, diag = 0;
  float last = 0;

  uint16_t frame(uint16_t value) {
    digitalWrite(CS, LOW);
    delayMicroseconds(1);
    uint16_t word = SPI.transfer16(value);
    digitalWrite(CS, HIGH);
    delayMicroseconds(2);
    return word;
  }
  bool readReg(uint16_t address, uint16_t &result) {
    uint16_t command = 0x4000u | (address & 0x3fffu);
    if (__builtin_parity(command)) command |= 0x8000;
    SPI.beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE1));
    frame(command);
    uint16_t value = frame(0);  // one-frame response latency
    SPI.endTransaction();
    if (__builtin_parity(value) || (value & 0x4000)) return false;
    result = value & 0x3fff;
    return true;
  }
  float getSensorAngle() override {
    good = readReg(0x3ffd, diag) && (diag & 0x0f00) == 0x0100
        && readReg(0x3fff, counts);
    if (!good) { off(); return last; }
    return last = counts * RAD_PER_COUNT;
  }
  void start() { Sensor::init(); }
} enc;

#if BENCH_DRIVE
// No EN pin is passed to SimpleFOC. motor.init() can set up PWM with REQUEST low.
BLDCDriver3PWM driver(PA, PB, PC);
BLDCMotor motor(POLES_PAIRS);
bool ready = false, calibrated = false, released = false;
bool allowed() { return digitalRead(HELD) == HIGH && digitalRead(FAULT_N) == HIGH; }

bool permit(float ref, float excursion) {
  if (!allowed() || !enc.good || fabsf(wrap(enc.last-ref)) > excursion) return false;
  while (Serial.available()) {
    int c = Serial.read();
    if (c != '\n' && c != '\r') return false;
  }
  return true;
}

void stop(bool ok) {
  off();
  motor.disable();
  released = false;
  if (!ok) calibrated = false;
  Serial.println(ok ? "OFF - release key" : "TRIP - check hardware, release, recalibrate");
}

bool calibrate() {
  // Bounded-duration alignment, no library search over full travel.
  calibrated = false;
  const float ref = enc.last;
  float a = 0, b = 0;
  motor.enable();
  motor.setPhaseVoltage(0, 0, 0);
  if (!permit(ref, 0.52f)) return false;
  digitalWrite(REQUEST, HIGH);
  const uint32_t start = millis();
  for (;;) {
    enc.update();
    uint32_t ms = millis() - start;
    if (!permit(ref, 0.52f) || ms > 1900) return false;
    float fraction = ms < 400 ? 0 : ms < 700 ? (ms-400)/300.0f :
                     ms < 1100 ? 1 : ms < 1400 ? (1400-ms)/300.0f : 0;
    motor.setPhaseVoltage(ALIGN_V, 0, 1.5f*PI + fraction*PI/2);
    if (ms < 400) a = enc.last;
    if (ms >= 700 && ms < 1100) b = enc.last;
    if (ms >= 1800) break;
    delay(1);
  }
  off();
  float travel = wrap(b - a), expected = PI/(2*POLES_PAIRS);
  if (fabsf(fabsf(travel)-expected)>0.040f || fabsf(wrap(enc.last-a))>0.025f)
    return false;
  const int sign = travel > 0 ? 1 : -1;
  motor.sensor_direction = sign > 0 ? Direction::CW : Direction::CCW;
  motor.zero_electric_angle = fmodf(sign*enc.last*POLES_PAIRS+32*PI,2*PI);
  // Both parameters already set. No alignment will be energized by initFOC.
  if (!motor.initFOC() || !enc.good) return false;
  Serial.printf("dir=%d zero=%.5f travel=%.5f rad\n",sign,motor.zero_electric_angle,travel);
  return calibrated = true;
}

bool hold() {
  const float ref = enc.last;
  motor.enable();
  motor.move(0);
  motor.loopFOC();
  if (!permit(ref,0.10f)) return false;
  digitalWrite(REQUEST,HIGH);
  uint32_t start = millis(), last = micros();
  while (millis()-start < 1500) {
    motor.loopFOC();
    uint32_t now = micros();
    if (!permit(ref,0.10f) || now-last > 10000) return false;
    last = now;
    float err = (int)motor.sensor_direction * wrap(ref - enc.last);
    motor.move(constrain(2.0f*err,-HOLD_V,HOLD_V));
    delayMicroseconds(100);
  }
  off();
  return true;
}
#endif

void setup() {
  pinMode(REQUEST,OUTPUT); off();
  pinMode(HELD,INPUT_PULLDOWN); pinMode(FAULT_N,INPUT);
  pinMode(CS,OUTPUT); digitalWrite(CS,HIGH);
  Serial.begin(115200);
  SPI.begin(18,19,23,CS);
  delay(100);
  enc.start();
#if BENCH_DRIVE
  driver.voltage_power_supply = BUS;
  driver.voltage_limit = BUS;
  driver.pwm_frequency = 25000;
  motor.controller = MotionControlType::torque;
  motor.torque_controller = TorqueControlType::voltage;
  motor.voltage_limit = ALIGN_V;
  motor.voltage_sensor_align = ALIGN_V;
  motor.linkDriver(&driver);
  motor.linkSensor(&enc);
  if (driver.init()) {
    motor.init();  // v2.3.3: void
    ready = motor.motor_status == FOCMotorStatus::motor_uncalibrated;
  }
  off();
  if (ready) motor.disable();
  Serial.println(ready ? "BENCH DISABLED. release, hold key + C, repeat + H" : "PWM init failed");
#else
  Serial.println("READ ONLY - bridge off");
#endif
}

void loop() {
  enc.update();
#if BENCH_DRIVE
  if (!enc.good || !digitalRead(FAULT_N)) calibrated = false;
  if (!digitalRead(HELD)) released = true;
  if (Serial.available()) {
    const int c = Serial.read();
    if (ready && released && allowed() && enc.good && (c=='C' || (c=='H' && calibrated))) {
      released = false;
      stop(c=='C' ? calibrate() : hold());
    }
  }
#endif
  static uint32_t t = 0;
  if (millis()-t >= 200) {
    t = millis();
    Serial.printf("valid=%u angle14=%u diag=%04x enable=0\n",enc.good,enc.counts,enc.diag);
  }
  delay(1);
}
