/*
 * FPV-PID-LAB-01 · in-memory controller for an Acro quad.
 * Copyright 2026 zhaozhongyu094-afk. GPL-3.0-or-later.
 * Adapted in part from WebFPVSimulator src/native/bf/bf_glue.c
 * (Mathew-Harvey, d395b040b13f81ffeb3cafc79a513fe212096625, GPLv3+).
 * Standalone ABI, direct profile access, 4 kHz, external plant, no hardware.
 */
#include <math.h>
#include <string.h>
#include "common/axis.h"
#include "common/maths.h"
#include "common/filter.h"
#include "config/config.h"
#include "config/feature.h"
#include "drivers/accgyro/accgyro.h"
#include "build/debug.h"
#include "drivers/dshot.h"
#include "drivers/dshot_command.h"
#include "fc/controlrate_profile.h"
#include "fc/rc.h"
#include "fc/rc_controls.h"
#include "fc/rc_modes.h"
#include "fc/runtime_config.h"
#include "flight/imu.h"
#include "flight/dyn_notch_filter.h"
#include "flight/mixer.h"
#include "flight/mixer_init.h"
#include "flight/pid.h"
#include "flight/pid_init.h"
#include "flight/rpm_filter.h"
#include "pg/motor.h"
#include "pg/rx.h"
#include "rx/rx.h"
#include "sensors/gyro.h"
#include "sensors/gyro_init.h"
#include "sensors/sensors.h"
#include "fc/core.h"

#if !defined(USE_D_MIN) || !defined(USE_FEEDFORWARD) || !defined(USE_TPA_MODE) || !defined(USE_RC_SMOOTHING_FILTER)
#error Required Betaflight features are missing
#endif
#define API(name) __attribute__((export_name(#name)))
enum { HZ = 4000, DT_US = 1000000/HZ, RX_DIV = HZ/250, WARM_US = 1600000 };
extern uint32_t sim_bf_now_us;
extern uint16_t sim_bf_sag_cell_cv;
extern void pgResetFn_controlRateProfiles(controlRateConfig_t *);
extern void pgResetFn_rxConfig(rxConfig_t *);
extern void pgResetFn_motorConfig(motorConfig_t *);
extern void pgResetFn_mixerConfig(mixerConfig_t *);
extern void pgResetFn_gyroConfig(gyroConfig_t *);
extern const pidConfig_t pgResetTemplate_pidConfig;
extern const flight3DConfig_t pgResetTemplate_flight3DConfig;
extern const dynNotchConfig_t pgResetTemplate_dynNotchConfig;
extern const rpmFilterConfig_t pgResetTemplate_rpmFilterConfig;
float rcData[MAX_SUPPORTED_RC_CHANNEL_COUNT];
struct pidProfile_s *currentPidProfile;

// No dynamic allocation. The host copies numeric values, never pointers.
static float inputs[12];  // sensor dps, stick RPYT, rotor Hz, cell V
static float output[32];  // duty, followed by triples of feedback and PID data
static int profile[32];   // see app/config.js for order and validated ranges
static float rotorHz[4], rpmGain;
static uint32_t tick;
API(lab_in) float *lab_in(void) { return inputs; }
API(lab_out) float *lab_out(void) { return output; }
API(lab_config) int *lab_config(void) { return profile; }
API(lab_hz) int lab_hz(void) { return HZ; }

static bool sample(gyroDev_t *dev) {
    for (int i=0;i<3;i++) {
        float counts = inputs[i]/GYRO_SCALE_2000DPS;
        dev->gyroADCRaw[i] = (int16_t)lrintf(constrainf(counts,-32768.f,32767.f));
        output[28+i] = dev->gyroADCRaw[i]*GYRO_SCALE_2000DPS;
    }
    return true;
}
float getMotorFrequencyHz(uint8_t m) { return m<4 ? rotorHz[m] : 0; }
float getMinMotorFrequencyHz(void) {
    return fminf(fminf(rotorHz[0],rotorHz[1]),fminf(rotorHz[2],rotorHz[3]));
}
bool isLaunchControlActive(void) { return false; }
bool isFlipOverAfterCrashActive(void) { return false; }
bool motorIsEnabled(void) { return true; }
bool motorIsMotorEnabled(uint8_t i) { return i<4; }
float motorConvertFromExternal(uint16_t v) { return v; }
uint16_t motorConvertToExternal(float v) { return (uint16_t)fmaxf(0,v); }
float getDigitalIdleOffset(const motorConfig_t *m) { return m->digitalIdleOffsetValue * .0001f; }
void motorInitEndpoints(const motorConfig_t *m, float limit, float *lo, float *hi,
                        float *stop, float *revHigh, float *revLow) {
    *stop = DSHOT_CMD_MOTOR_STOP;
    *lo = DSHOT_MIN_THROTTLE + DSHOT_RANGE * getDigitalIdleOffset(m);
    *hi = DSHOT_MIN_THROTTLE + DSHOT_RANGE * limit;
    *revHigh = DSHOT_3D_FORWARD_MIN_THROTTLE;
    *revLow = *revHigh - 1;
}

// A cold reset is a new WASM instance, so all file-level statics reset too.
static void configure(void) {
    pidProfile_t *p = currentPidProfile;
    controlRateConfig_t *r = currentControlRateProfile;
    r->rates_type = RATES_TYPE_ACTUAL;
    for (int i=0;i<3;i++) {
        int *a = profile + i*8;
        p->pid[i] = (pidf_t){ .P=a[0],.I=a[1],.D=a[2],.F=a[3] };
        p->d_min[i] = a[4];
        r->rcRates[i] = a[5]/10;
        r->rates[i] = a[6]/10;
        r->rcExpo[i] = a[7];
        r->rate_limit[i] = 1998;
    }
    // A fixed PT1 LPF1 on both chains keeps the chosen cutoffs unambiguous.
    gyroConfigMutable()->gyro_lpf1_dyn_min_hz = 0;
    gyroConfigMutable()->gyro_lpf1_type = FILTER_PT1;
    gyroConfigMutable()->gyro_lpf1_static_hz = profile[24];
    gyroConfigMutable()->gyro_lpf2_static_hz = 500;
    p->dterm_lpf1_dyn_min_hz = 0;
    p->dterm_lpf1_type = FILTER_PT1;
    p->dterm_lpf1_static_hz = profile[25];
    p->dterm_lpf2_static_hz = 150;
    p->tpa_rate = profile[26];
    p->tpa_breakpoint = profile[27];
    p->tpa_mode = profile[28] ? TPA_MODE_PD : TPA_MODE_D;
    p->tpa_low_rate = 0;
    rpmFilterConfigMutable()->rpm_filter_harmonics = profile[29];
    dynNotchConfigMutable()->dyn_notch_count = profile[30];
    p->pidSumLimitYaw = 500;
    p->throttle_boost = 0;
}
API(lab_read) void lab_read(void) {
    const pidProfile_t *p = currentPidProfile;
    const controlRateConfig_t *r = currentControlRateProfile;
    for(int i=0;i<3;i++) {
        int *a = profile+i*8;
        a[0]=p->pid[i].P; a[1]=p->pid[i].I; a[2]=p->pid[i].D;
        a[3]=p->pid[i].F; a[4]=p->d_min[i]; a[5]=10*r->rcRates[i];
        a[6]=10*r->rates[i]; a[7]=r->rcExpo[i];
    }
    profile[24]=gyroConfig()->gyro_lpf1_static_hz;
    profile[25]=p->dterm_lpf1_static_hz;
    profile[26]=p->tpa_rate;
    profile[27]=p->tpa_breakpoint;
    profile[28]=(p->tpa_mode==TPA_MODE_PD);
    profile[29]=rpmFilterConfig()->rpm_filter_harmonics;
    profile[30]=dynNotchConfig()->dyn_notch_count;
}

API(lab_init) void lab_init(float standby) {
    pgResetFn_controlRateProfiles(controlRateProfilesMutable(0));
    pgResetFn_rxConfig(rxConfigMutable());
    pgResetFn_motorConfig(motorConfigMutable());
    pgResetFn_mixerConfig(mixerConfigMutable());
    pgResetFn_gyroConfig(gyroConfigMutable());
    *dynNotchConfigMutable() = pgResetTemplate_dynNotchConfig;
    *rpmFilterConfigMutable() = pgResetTemplate_rpmFilterConfig;
    *pidConfigMutable() = pgResetTemplate_pidConfig;
    *flight3DConfigMutable() = pgResetTemplate_flight3DConfig;
    currentPidProfile = pidProfilesMutable(0);
    resetPidProfile(currentPidProfile);
    currentControlRateProfile = controlRateProfilesMutable(0);
    mixerConfigMutable()->mixerMode = MIXER_QUADX;
    motorConfigMutable()->digitalIdleOffsetValue = 550;
    featureConfigMutable()->enabledFeatures = FEATURE_AIRMODE | FEATURE_ANTI_GRAVITY;
    featureInit();
    configure();
    pidConfigMutable()->pid_process_denom=1;
    gyro.targetLooptime=gyro.sampleLooptime=targetPidLooptime=DT_US;
    gyro.sampleRateHz=gyro.accSampleRateHz=HZ;
    gyro.gyroToUse=GYRO_CONFIG_USE_GYRO_1;
    gyro.rawSensorDev=&gyro.gyroSensor1.gyroDev;
    gyro.rawSensorDev->gyroAlign=CW0_DEG;
    gyro.rawSensorDev->scale=GYRO_SCALE_2000DPS;
    gyro.rawSensorDev->readFn=sample;
    gyroInitFilters();
    pidInit(currentPidProfile);
    initRcProcessing();
    initEscEndpoints();
    mixerInit(MIXER_QUADX);
    mixerInitProfile();
    mixerResetDisarmedMotors();
    // pidInit runs with zero registered motors on a fresh instance.
    // Allocate and schedule all motor-specific notches after QUADX exists.
    rpmFilterInit(rpmFilterConfig(), DT_US);
    ENABLE_ARMING_FLAG(ARMED);
    pidStabilisationState(PID_STABILISATION_ON);
    updateActivatedModes();
    pidSetAntiGravityState(true);
    rpmGain=pt1FilterGain(rpmFilterConfig()->rpm_filter_lpf_hz,1.f/HZ);
    // Establish a receiver interval and give BF's smoothing a valid link
    // for >1s. This advances no body state or recorded time.
    rcData[ROLL]=rcData[PITCH]=rcData[YAW]=1500;
    rcData[THROTTLE]=1000+1000*standby;
    for(uint32_t us=4000;us<=WARM_US;us+=4000) {
        sim_bf_now_us=us;
        updateRcRefreshRate(us);
        updateRcCommands();
        processRcCommand();
    }
    pidResetIterm();
    lab_read();
}
API(lab_motors) int lab_motors(void) { return getMotorCount(); }

// Gains and rates take effect on the next update. Filter topology changes
// are replayed by the host from initial state instead of a mid-air reset.
API(lab_apply) void lab_apply(void) {
    configure();
    pidInitConfig(currentPidProfile);
    pidSetAntiGravityState(true);
    lab_read();
}

API(lab_step) void lab_step(void) {
    sim_bf_now_us = WARM_US + 4000 + tick*DT_US;
    sim_bf_sag_cell_cv = (uint16_t)lrintf(inputs[11]*100);
    for(int i=0;i<4;i++) rotorHz[i]+=rpmGain*(inputs[7+i]-rotorHz[i]);
    gyroUpdate();
    gyroFiltering(sim_bf_now_us);
    if(tick%RX_DIV==0) {
        rcData[ROLL]=1500+500*inputs[3];
        rcData[PITCH]=1500+500*inputs[4];
        // BF reverses yaw in updateRcCommands. Internal axes are FLU.
        rcData[YAW]=1500-500*inputs[5];
        rcData[THROTTLE]=1000+1000*inputs[6];
        updateRcRefreshRate(sim_bf_now_us);
        updateRcCommands();
    }
    processRcCommand();
    pidController(currentPidProfile,sim_bf_now_us);
    mixTable(sim_bf_now_us);
    for(int i=0;i<4;i++)
        output[i]=constrainf((motor[i]-DSHOT_MIN_THROTTLE)/(float)DSHOT_RANGE,0,1);
    for(int i=0;i<3;i++) {
        output[4+i]=getSetpointRate(i);
        output[7+i]=gyro.gyroADCf[i];
        output[10+i]=pidData[i].P;
        output[13+i]=pidData[i].I;
        output[16+i]=pidData[i].D;
        output[19+i]=pidData[i].F;
        output[22+i]=pidData[i].Sum;
    }
    output[25]=getMotorMixRange();
    output[26]=pidRuntime.tpaFactor;
    output[27]=rcData[THROTTLE];
    output[31]=tick++;
}
