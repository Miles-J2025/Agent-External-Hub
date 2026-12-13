// Compile the actual sketch against deterministic GPIO, time and SPI stubs.
#include "../../electronics/bench/src/main.cpp"
static void cycle(bool held,int command=-1) {
  sim::held=held;
  sim::command=command;
  loop();
  assert(!sim::enabled);
}
int main(){
  setup();
  cycle(true,'C');                        // held on startup
  assert(sim::rises==0);
  cycle(false);
  cycle(true,'H');                        // uncalibrated
  assert(sim::rises==0);
  sim::fault=true;
  cycle(true,'C');
  sim::fault=false;
  sim::diag=0x0500;
  cycle(true,'C');
  sim::diag=0x0100;
  sim::corrupt=true;
  cycle(true,'C');
  sim::corrupt=false;
  assert(sim::rises==0);
#if BENCH_DRIVE
  cycle(false);
  sim::deadline=micros()+45000;
  cycle(true,'C');
  assert(!calibrated && micros()<sim::deadline+3000);
  sim::deadline=0;
  cycle(false);
  sim::jam=true;
  cycle(true,'C');
  assert(!calibrated);
  sim::jam=false;
  cycle(false);
  cycle(true,'C');
  assert(calibrated);
  int before=sim::rises;
  cycle(true,'H');                        // no release between commands
  assert(sim::rises==before);
  cycle(false);
  uint32_t start=micros();
  cycle(true,'H');
  assert(sim::rises==before+1 && micros()-start<1503000 && micros()-start>=1499000);
  cycle(false);
  sim::deadline=micros()+20000;
  cycle(true,'H');
  assert(!calibrated && micros()<sim::deadline+2200);
  puts("PASS BENCH GPIO mock: startup, missing calibration, fault, AGC, parity, release during C, jam, C, re-arm, H timeout, release during H");
#else
  for(int i=0;i<256;i++){cycle(false);cycle(true,i);}
  assert(sim::rises==0);
  puts("PASS READ_ONLY GPIO mock: no enable request for any input byte");
#endif
  return 0;
}
