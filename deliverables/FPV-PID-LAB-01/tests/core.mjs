// SPDX-License-Identifier: GPL-3.0-or-later
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import L from '../tools/engine.mjs';
import '../app/course.js';
import '../app/radio.js';

let count=0;
function check(title,test) {
  const value=test();
  console.log('PASS',++count,title,...(value===undefined?[]:[value]));
}
const near=(a,b,tol=1e-7)=>assert.ok(Math.abs(a-b)<=tol,'expected '+a+' near '+b);
const fmt=v=>Number(v.toFixed(5));
const clone=structuredClone;
const ground=L.init(), def=L.defaults();
const launch=(name,axis=1,p=def,extra={})=>new L.Flight(L.recipe(name,axis,p,extra)).finish();
const cfg=(key,val)=>L.set(L.defaults(),key,val);
const zero=[0,0,0,0,0,0,0];
function digest(f) {
  const h=createHash('sha256');
  for(const block of f.trace.blocks) h.update(block);
  return h.update(JSON.stringify([f.craft.seed,f.craft.tick,f.craft.pos,f.craft.q])).digest('hex');
}
check('WASM 4 kHz • 31 parameter readbacks & constraints',()=>{
  const c=new L.Controller(def);
  assert.equal(c.raw.length,31);assert.deepEqual([...c.raw],L.flatten(def));
  for(const key of L.paths) {
    const v=L.get(def,key),[,lo,hi,step]=L.field(key);
    const edited=cfg(key,v===hi?v-step:v+step);
    const c2=new L.Controller(edited); c2.e.lab_read();
    assert.deepEqual([...c2.raw],L.flatten(edited));
    assert.throws(()=>new L.Controller(cfg(key,hi+step)));
    assert.throws(()=>new L.Controller(cfg(key,NaN)));
  }
  assert.throws(()=>c.apply(cfg('gyroHz',150)));
  c.apply(cfg('roll.p',88)); c.e.lab_read();assert.equal(c.raw[0],88);
});
check('free fall, zero external moment and idle',()=>{
  const s=new L.Craft(def,L.init('air'));
  s.n.fill(0);
  for(let i=0;i<400;i++) s.advance([0,0,0,0],zero);
  near(s.vel[2],-.980665,.01);near(s.pos[2],18-.04903325,.001);
  assert.deepEqual(s.omega,[0,0,0]);assert.deepEqual(s.q,[1,0,0,0]);
  const idle=new L.Craft(def,ground);
  for(let j=0;j<1000;j++) idle.step(zero);
  near(idle.pos[2],L.model.floor);
  assert.ok(idle.fc.output[0]>.054 && idle.fc.output[0]<.057);
});
check('QUADX motor arm, rotation sign, and finite spool-up',()=>{
  for(let m=0;m<4;m++) {
    const s=new L.Craft(def,ground),u=[0,0,0,0];u[m]=1;
    s.advance(u,zero);
    assert.ok(s.n[m]>0 && s.n[m]<.03);
    assert.equal(Math.sign(s.omega[0]),m<2?-1:1);
    assert.equal(Math.sign(s.omega[1]),m%2===0?1:-1);
    assert.equal(Math.sign(s.omega[2]),[1,-1,-1,1][m]);
  }
});
check('10 s hover without altitude feedback',()=>{
  const f=launch('hover'), c=f.craft;
  assert.equal(c.stop,''); assert.ok(Math.abs(c.pos[2]-18)<.2);
  assert.ok(Math.max(...L.euler(c.q).map(Math.abs))<.2);
  return JSON.stringify({throttle:L.hover(),drift_m:c.pos.map((v,i)=>fmt(v-(i===2?18:0)))});
});
check('three independent axes and hot P/I/D/FF routing',()=>{
  for(const [a,axis] of L.AXES.entries()) {
    const record=L.recipe('step',a,def);
    const baseline=new L.Flight(record).finish(), t=baseline.trace;
    assert.ok(t.at(.8)[11+a]>80);
    for(let i=0;i<3;i++) if(a!==i) assert.ok(Math.abs(t.at(.8)[11+i])<1);
    for(const [k,col] of [['p',27],['i',30],['d',33],['ff',36]]) {
      const v=k==='d'&&a===2?22:0;
      const edit=cfg(axis+'.'+k,v);
      const f=new L.Flight({...record,changes:[{at:75,profile:edit}]}).finish();
      let delta=0;
      for(let i=2000;i<3720;i++) delta+=Math.abs(f.trace.value(i,col+a)-t.value(i,col+a));
      assert.ok(delta>1,'term unchanged '+axis+'.'+k);
      assert.deepEqual(f.trace.at(.25),t.at(.25));
    }
  }
});
check('fixed seed / cold reset / frame scheduler 24, 30, 60, 90, 144 Hz',()=>{
  const t=L.recipe('step',1,def), ref=digest(new L.Flight(t).finish());
  for(const fps of [24,30,60,90,144]) {
    const f=new L.Flight(L.validateTape(JSON.parse(JSON.stringify(t))));
    for(let frame=0;!f.done;frame++) f.runTo((frame+1)*L.HZ/fps);
    assert.equal(digest(f),ref);
  }
  assert.notEqual(digest(launch('step',1,def,{seed:2707})),ref);
  return ref;
});
check('script validation and strict one-key A/B',()=>{
  for(const name of Object.keys(L.cases).filter(n=>n!=='live')) {
    const t=L.recipe(name,1,def,{amount:.75});
    assert.equal(L.validateTape(t).name,name);
  }
  const t=L.recipe('step',1,def);
  const bad=clone(t);bad.frames[0][0]=.9;
  assert.equal(L.validateTape(bad).name,'live');
  assert.throws(()=>L.comparison(t,def));
  assert.throws(()=>L.comparison(t,L.set(cfg('roll.p',49),'yaw.ff',15)));
  const b=L.comparison(t,cfg('roll.p',22));
  assert.equal(b.key,'roll.p'); assert.equal(b.a.frames,b.b.frames);
  t.changes.push({at:5,profile:cfg('roll.i',0)});
  assert.throws(()=>L.comparison(t,cfg('roll.p',22)));
  t.frames[0][2]=NaN;assert.throws(()=>L.validateTape(t));
  assert.throws(()=>L.validateTape({...bad,frames:[[]]}));
});
check('saturation, noise, maximum settings and recovery',()=>{
  const hi=L.defaults();
  for(const k of L.paths) L.set(hi,k,L.field(k)[2]);
  const f=launch('punch',0,hi,{noise:8,resonance:8,amount:2});
  let sat=0;
  for(let i=0;i<f.trace.length;i++) {
    const v=f.trace.row(i); assert.ok(v.every(Number.isFinite));
    for(let j=39;j<43;j++) assert.ok(v[j]>=0 && v[j]<=1);
    near(Math.hypot(...v.slice(7,11)),1,1e-5);
    sat+=v[47];
  }
  assert.ok(sat>0);assert.ok(f.craft.stop!=='数值保护');
  const s=new L.Craft(def,L.init('air'));
  s.pos=[13,2.6,1];s.step(zero);assert.equal(s.stop,'撞击障碍');
  const reset=new L.Craft(def,ground);
  assert.equal(reset.stop,''); assert.equal(reset.time,0);assert.equal(reset.gate,0);
  return JSON.stringify({saturated:sat,frames:f.trace.length,stop:f.craft.stop||'end'});
});
check('camera direction from quaternion, no smoothing, analytic 90° and time series',()=>{
  const cam=L.camera([0,0,0],[Math.SQRT1_2,0,Math.SQRT1_2,0],0);
  near(cam.forward[2],-1);near(cam.right[1],-1);
  const f=launch('roll',0),t=f.trace;
  let integrated=0,err=0;
  for(let i=0;i<t.length;i+=4) {
    const row=t.row(i),q=row.slice(7,11),c=L.camera(Array.from(row.slice(1,4)),Array.from(q),20);
    near(row[0],i/t.rate,2e-7);
    const [w,x,y,z]=q;
    const ph=20*L.RAD;
    const qy=w*Math.sin(-ph/2)+y*Math.cos(ph/2);
    const qz=z*Math.cos(ph/2)+x*Math.sin(-ph/2);
    err=Math.max(err,Math.abs(c.forward[0]-(1-2*(qy*qy+qz*qz))));
    near(Math.hypot(...c.forward),1,5e-7);
    integrated+=row[11]*4/t.rate;
  }
  assert.ok(err<5e-7);assert.ok(integrated>350 && integrated<370);
  return JSON.stringify({samples:t.length/4,forwardError:err,integral_deg:fmt(integrated)});
});
check('12 physical gates • open-loop four-channel tape',()=>{
  const f=launch('course');
  assert.equal(f.craft.stop,'');assert.equal(f.craft.gate,12);assert.equal(f.craft.time,32);
  return JSON.stringify({seconds:f.craft.time,gates:f.craft.gate,sha256:digest(f)});
});
check('EdgeTX Classic synthetic 19/20 byte reports, buttons, deadband, polarity, endpoints',()=>{
  const view=new DataView(new ArrayBuffer(20));
  view.setUint8(0,129);view.setUint8(2,128);
  for(let i=0;i<8;i++) view.setUint16(3+i*2,[1024,2048,0,1034,2047,82,500,999][i],true);
  const raw=L.classic(view);
  assert.deepEqual(L.classic(new DataView(view.buffer,0,19)),raw);
  assert.equal(L.classic(new DataView(view.buffer,0,16)),null);
  assert.ok(raw.buttons[0]&&raw.buttons[7]&&raw.buttons[23]&&!raw.buttons[22]);
  const map=L.newMap(); map.reverse[1]=true;map.arm='b23';
  assert.deepEqual(L.decode(map,raw),{rc:[0,-1,0,0],arm:true});
  assert.throws(()=>L.checked({...map,axes:[1,1,2,3]},raw));
  view.setUint16(3,8000,true);assert.equal(L.classic(view),null);
  const cal=new L.Calibration({axes:[0,.1,0,-1]});
  cal.update({axes:[-.8,-.8,-1,-1]});cal.update({axes:[.9,1,.8,1]});
  assert.equal(cal.detect({axes:[0,-.7,0,-1]}),1);
  assert.equal(cal.detect({axes:[.85,-.8,0,-1]}),null);
  map.axes=[0,1,2,3];map.arm='key';
  const done=cal.finish(map,raw);
  assert.deepEqual(L.decode(done,{axes:[.9,-.8,.8,1]}).rc,[1,1,1,1]);
});
check('Gamepad disconnect, stale HID, high-throttle ARM inhibit and reconnect',()=>{
  const r=new L.Radio(),lock=new L.Interlock(),g={connected:true,axes:[0,0,-1,0,-1],buttons:[],index:1,id:'test'};
  r.pads=()=>[g];r.source='gp1';r.bound=g.id;r.map.arm='a4';
  assert.equal(lock.update(r.sample(0)),'');
  g.axes[2]=1;g.axes[4]=1;assert.equal(lock.update(r.sample(0)),'high');
  g.axes[2]=-1;assert.equal(lock.update(r.sample(0)),'');
  g.axes[4]=-1;lock.update(r.sample(0));g.axes[4]=1;
  assert.equal(lock.update(r.sample(0)),'on');
  assert.equal(lock.update(r.sample(10000)),'');
  g.connected=false;assert.equal(lock.update(r.sample(10000)),'lost');
  g.connected=true;assert.equal(lock.update(r.sample(10005)),'');assert.equal(lock.armed,false);
  r.source='hid';r.hid={opened:true};r.latest=L.gamepad(g);r.lastAt=500;
  assert.ok(r.sample(650));assert.equal(r.sample(651),null);
});
check('synthetic line FFT at 187.5 Hz, threshold suppresses tiny motion',()=>{
  const fake=(amp)=>({first:0,length:4096,rate:4000,value:i=>amp*Math.sin(2*Math.PI*187.5*i/4000)});
  near(L.spectrum(fake(3),0).hz,187.5);
  assert.equal(L.spectrum(fake(.02),0).hz,null);
});
console.log('PASS all',count,'checks');
