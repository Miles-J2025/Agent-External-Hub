// SPDX-License-Identifier: GPL-3.0-or-later
// Inputs are time indexed. A/B never copies a pose from A into B.
(() => {
  'use strict';
  const L=globalThis.Lab,{RX,DIV,HZ}=L;
  const cases={course:'穿门航线',step:'阶跃与回中',load:'持续扰动',sweep:'扫频跟踪',
    punch:'拉升与转向',roll:'拉升翻滚',hover:'平杆悬停',live:'我的飞行'};
  const span={course:32,step:2.2,load:2.5,sweep:4.8,punch:2.4,roll:3,hover:10};
  let courseBytes;
  const schema='fpv-pid-lab/bf451-k5-v1';
  const MAX_SEC=120;
  function tape(name,axis,profile,start) {
    return {schema,name,axis,rxHz:RX,initial:L.initial(start),profile:L.validate(profile),
      changes:[],frames:[]};
  }
  function script(name,axis,t,amount) {
    const h=L.hover();
    const f=[0,0,0,h,0,0,0];
    if(name==='step' && t>=.5 && t<.9) f[axis]=.38*amount;
    if(name==='load' && t>=.5 && t<1.7) f[4+axis]=.048*amount;
    if(name==='sweep' && t>=.5 && t<4.1) {
      const s=t-.5;
      f[axis]=.32*amount*Math.sin(Math.PI*2*(1.5*s+(.5*22.5/3.6)*s*s));
    }
    if(name==='punch' && t>=.4 && t<1.05) {
      f[3]=.82;
      f[axis]=.22*amount*Math.sin(2*Math.PI*5*(t-.4));
    }
    if(name==='roll') {
      if(t>=.25 && t<.6) f[3]=.56;
      if(t>=.6 && t<1.16) f[3]=.095;
      if(t>=.6 && t<1.16) f[0]=1;
      if(t>=1.16 && t<1.45) f[3]=.37;
    }
    if(name==='course') {
      courseBytes??=new DataView(Uint8Array.from(atob(globalThis.COURSE),c=>c.charCodeAt(0)).buffer);
      const pos=Math.floor(Math.round(t*RX)/4)*8;
      for(let i=0;i<4;i++) f[i]=courseBytes.getInt16(pos+2*i,true)/10000;
    }
    return f;
  }
  function recipe(name,axis,profile,settings={}) {
    if(!(name in span) || !(axis>=0 && axis<=2 && Number.isInteger(axis))) throw Error('实验类型无效');
    const start=L.init(name==='course'?'ground':'air',settings.seed??10517);
    start.noise=settings.noise??1; start.resonance=settings.resonance??0;
    const result=tape(name,axis,profile,start);
    const amount=L.clamp(settings.amount??1,.25,2);
    for(let i=0;i<span[name]*RX;i++) result.frames.push(script(name,axis,i/RX,amount));
    return result;
  }
  function validateTape(o) {
    if(o?.schema!==schema || o.rxHz!==RX || !Object.hasOwn(cases,o.name) ||
        ![0,1,2].includes(o.axis) || !Array.isArray(o.frames) ||
        o.frames.length<1 || o.frames.length>RX*MAX_SEC ||
        !Array.isArray(o.changes) || o.changes.length>256) throw Error('录制版本、长度或实验信息无效');
    const result=tape(o.name,o.axis,o.profile,o.initial);
    for(const f of o.frames) {
      if(!Array.isArray(f) || f.length!==7 ||
         f.some((x,i)=>!Number.isFinite(x)||Math.abs(x)>(i<4?1:.2)) || f[3]<0)
        throw Error('无效的摇杆或扰动帧');
      result.frames.push(f.slice());
    }
    if(o.ticks!==undefined) {
      if(!Number.isInteger(o.ticks) || o.ticks<=(result.frames.length-1)*DIV ||
        o.ticks>result.frames.length*DIV || o.name!=='live') throw Error('无效的录制时长');
      result.ticks=o.ticks;
    }
    let prev=-1, cfg=result.profile;
    for(const event of o.changes) {
      const profile=L.validate(event.profile);
      if(!Number.isInteger(event.at) || event.at<0 || event.at>=result.frames.length ||
         event.at<=prev || L.diff(cfg,profile).some(k=>L.cold.has(k))) throw Error('无效的热更新事件');
      prev=event.at; cfg=profile;
      result.changes.push({at:event.at,profile});
    }
    // Do not label arbitrary imported sticks with the standard test windows.
    if(o.name!=='live') {
      const n=o.name, a=o.axis;
      const mag=n==='step'?result.frames[125]?.[a]/.38:n==='load'?result.frames[125]?.[4+a]/.048:
        ['sweep','punch'].includes(n)?result.frames[134]?.[a]/script(n,a,134/RX,1)[a]:1;
      if(!Number.isFinite(mag) || mag<.24999 || mag>2.00001 || result.frames.length!==span[n]*RX ||
         result.changes.length || result.frames.some((f,i)=>{
           const ref=script(n,a,i/RX,mag);
           return f.some((v,j)=>Math.abs(v-ref[j])>1e-8);
         })) result.name='live';
    }
    return result;
  }
  function comparison(record,profile) {
    const b=L.validate(profile);
    if(record.changes.length) throw Error('这段记录含飞行中改参，可原样回放。请先固定参数录一段新飞行再做单变量对比。');
    const keys=L.diff(record.profile,b);
    if(keys.length!==1) throw Error('A 与 B 需恰好相差一个参数，当前差异 '+keys.length+' 项');
    return {key:keys[0],a:record,b:{...record,profile:b}};
  }
  class Flight {
    constructor(record) {
      this.record=record;
      this.trace=new L.Trace(['live','course','hover'].includes(record.name)?1000:HZ);
      this.craft=new L.Craft(record.profile,record.initial,this.trace);
      this.event=0;
      this.endTick=record.ticks??record.frames.length*DIV;
    }
    get done(){return !!this.craft.stop || this.craft.tick>=this.endTick;}
    runTo(target) {
      const c=this.craft,r=this.record;
      const end=Math.min(Math.floor(target),this.endTick);
      while(!c.stop && c.tick<end) {
        const i=Math.floor(c.tick/DIV);
        if(c.tick%DIV===0 && this.event<r.changes.length && r.changes[this.event].at===i) {
          c.fc.apply(r.changes[this.event++].profile);
        }
        c.step(r.frames[i]);
      }
      return this;
    }
    finish(){return this.runTo(Infinity);}
  }
  function csv(trace) {
    const chunks=['simulated_fpv_pid_lab,'+L.columns.join(',')+'\r\n'];
    for(let start=trace.first;start<trace.length;start+=2048) {
      const rows=[];
      for(let i=start;i<Math.min(start+2048,trace.length);i++)
        rows.push('1,'+Array.from(trace.row(i),v=>Number(v.toFixed(7))).join(',')+'\r\n');
      chunks.push(rows.join(''));
    }
    return chunks;
  }
  Object.assign(L,{cases,MAX_SEC,tape,recipe,validateTape,comparison,Flight,csv});
})();
