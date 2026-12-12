// SPDX-License-Identifier: GPL-3.0-or-later
// All controller parameters are integers in native Betaflight units except
// Actual center/max, which are exposed as deg/s and stored in tens in C.
(() => {
  'use strict';
  const L = globalThis.Lab = {};
  const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));
  const AXES = ['roll', 'pitch', 'yaw'];
  const labels = ['横滚', '俯仰', '偏航'];
  const fields = {
    p: ['P',0,200,1], i: ['I',0,200,1], d: ['D',0,150,1], ff: ['FF',0,1000,1],
    dMin: ['D min',0,150,1], center: ['中心 °/s',10,500,10],
    max: ['满杆 °/s',100,1500,10], expo: ['Expo %',0,100,1]
  };
  const extra = {
    gyroHz:['Gyro LPF1 · Hz',0,800,5], dHz:['D LPF1 · Hz',0,500,5],
    tpa:['TPA · %',0,100,1], breakUs:['TPA 起点 · μs',1000,1990,10],
    tpaPD:['TPA 模式',0,1,1], rpm:['RPM 谐波数',0,3,1], notch:['动态陷波数',0,5,1]
  };
  function axis(p,i,d,ff,dMin,center=160,max=680,expo=15) {
    return {p,i,d,ff,dMin,center,max,expo};
  }
  const defaults = () => ({
    roll:axis(45,80,40,120,30), pitch:axis(47,84,46,125,34), yaw:axis(75,55,0,180,0,140,560,15),
    gyroHz:250, dHz:95, tpa:65, breakUs:1350, tpaPD:0, rpm:3, notch:0
  });
  const paths = AXES.flatMap(a => Object.keys(fields).map(f => a+'.'+f)).concat(Object.keys(extra));
  const cold = new Set(['gyroHz','dHz','rpm','notch']);
  const get = (p,k) => k.split('.').reduce((o,s) => o?.[s],p);
  const set = (p,k,v) => {
    if(!paths.includes(k)) throw Error('未知参数');
    const [a,b]=k.split('.');
    if(b) p[a][b]=v; else p[a]=v;
    return p;
  };
  function field(k) { return k.includes('.') ? fields[k.split('.')[1]] : extra[k]; }
  function label(k) {
    const [a,b]=k.split('.');
    return b ? labels[AXES.indexOf(a)]+' '+fields[b][0] : extra[k][0];
  }
  function validate(p) {
    const result=defaults();
    for(const key of paths) {
      const v=get(p,key), [,lo,hi,step]=field(key);
      if(!Number.isInteger(v) || v<lo || v>hi || (v-lo)%step)
        throw Error(label(key)+' 需在 '+lo+'–'+hi+' 之间，步长 '+step);
      set(result,key,v);
    }
    for(const a of AXES) if(result[a].max < result[a].center)
      throw Error(label(a+'.max')+' 不能低于中心灵敏度');
    return result;
  }
  const diff = (a,b) => paths.filter(k => get(a,k)!==get(b,k));
  const flatten = p => paths.map(k=>get(p,k));
  const HZ=4000, RX=250, DIV=HZ/RX, DT=1/HZ, RAD=Math.PI/180, DEG=180/Math.PI;
  const model = Object.freeze({
    name:'Kestrel 5 · 6S', id:'k5-1', mass:0.68, wheelbase:0.222,
    inertia:Object.freeze([0.00225,0.0027,0.00435]), rotorJ:0.0000014,
    maxRpm:26500, thrustN:13.239, yawArm:0.0135, motorUp:0.015, motorDown:0.019,
    loadCurve:0.62, cells:6, volts:24.6, resistance:0.032, currentFull:31,
    drag:Object.freeze([0.017,0.019,0.046]), linearDrag:0.055,
    damping:Object.freeze([0.0026,0.003,0.004]), angularDrag:0.00016,
    floor:0.075, radius:0.155, gravity:9.80665, rpmIdle:0.055
  });
  // BF starts throttle travel at mincheck=1050. Invert the static motor,
  // battery and idle laws; the real loop still has motor lag and RC rounding.
  function hover() {
    const m=model, n=Math.sqrt(m.mass*m.gravity/(4*m.thrustN));
    const v=m.volts-m.resistance*(1.1+4*m.currentFull*n**3);
    const duty=n*(1+m.loadCurve*n)/(1+m.loadCurve)*m.volts/v;
    return (Math.round(1000*(.05+.95*(duty-m.rpmIdle)/(1-m.rpmIdle)))+.5)/1000;
  }
  const bf = new WebAssembly.Module(Uint8Array.from(atob(globalThis.BF451),c=>c.charCodeAt(0)));
  if(WebAssembly.Module.imports(bf).length!==0) throw Error('控制模块需要外部导入');
  class Controller {
    constructor(config,standby=0) {
      this.standby=standby;
      const e=this.e=new WebAssembly.Instance(bf,{}).exports;
      e._initialize();
      if(e.lab_hz()!==HZ) throw Error('仿真时基不匹配');
      const b=e.memory.buffer;
      this.input=new Float32Array(b,e.lab_in(),12);
      this.output=new Float32Array(b,e.lab_out(),32);
      this.raw=new Int32Array(b,e.lab_config(),paths.length);
      this.apply(config);
    }
    apply(config) {
      config=validate(config);
      if(this.config && diff(config,this.config).some(k=>cold.has(k)))
        throw Error('滤波拓扑变化需从初态重算');
      this.raw.set(flatten(config));
      if(this.config) this.e.lab_apply(); else this.e.lab_init(this.standby);
      this.e.lab_read();
      if(this.e.lab_motors()!==4) throw Error('QUADX 混控初始化失败');
      if(flatten(config).some((v,i)=>this.raw[i]!==v)) throw Error('控制器参数回读不一致');
      this.config=config;
    }
  }
  Object.assign(L,{AXES,labels,fields,extra,defaults,paths,cold,get,set,field,label,validate,
    diff,flatten,clamp,HZ,RX,DIV,DT,RAD,DEG,model,hover,Controller,version:'1.0.0'});
})();
