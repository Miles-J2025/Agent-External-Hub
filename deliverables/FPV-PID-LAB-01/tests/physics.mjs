// SPDX-License-Identifier: GPL-3.0-or-later
import L from '../tools/engine.mjs';
import '../app/course.js';
import assert from 'node:assert/strict';
const {model:m,HZ,DT}=L,rc=[0,0,0,0,0,0,0],flat=[0,0,0,0];
const fixed=n=>Number(n.toFixed(6));
const near=(a,b,epsilon=1e-7)=>assert.ok(Math.abs(a-b)<epsilon,a+' versus '+b);
const fresh=()=>new L.Craft(L.defaults(),L.init('air'));
const pass=(name,values={})=>console.log('PASS',name,JSON.stringify(values));
{
  const s=fresh();
  s.n.fill(0);
  s.advance([1,1,1,1],rc);
  near(s.n[0],(Math.sqrt(1+4*m.loadCurve*(1+m.loadCurve)*s.voltage/m.volts)-1)/(2*m.loadCurve)
    *(1-Math.exp(-DT/m.motorUp)),.00001);
  for(let i=1;i<2000;i++) s.advance([1,1,1,1],rc);
  const n=s.n[0],voltage=s.voltage;
  assert.ok(voltage<22.8 && voltage>20);near(s.omega[0],0);near(s.omega[1],0);near(s.omega[2],0);
  for(let i=0;i<76;i++)s.advance(flat,rc);
  near(s.n[0]/n,Math.exp(-1),1e-9);
  pass('battery sag, equal rotors and 19 ms decay',{loadedV:fixed(voltage),remaining:fixed(s.n[0]/n)});
}
{
  const s=fresh();
  s.q=[Math.SQRT1_2,0,Math.SQRT1_2,0];
  s.advance([.27,.27,.27,.27],rc);
  near(s.vel[2],-DT*m.gravity);near(s.vel[1],0);
  assert.ok(s.vel[0]>0);
  pass('90 deg pitch rotates thrust into horizontal acceleration only');
}
{
  const nominal=L.recipe('hover',0,L.defaults(),{noise:0});
  const i=nominal.frames[0],stop=nominal.frames.length;
  const nr=new L.Flight(nominal).finish(),r=nr.trace;
  const noiseFreeDrift=nr.craft.pos[2]-18;
  near(nr.craft.pos[0],0);near(nr.craft.pos[1],0);
  let worst=0,lat=0;
  for(const seed of [1,7,232,771,1213,500000,4294967295]){
    const f=new L.Flight(L.recipe('hover',0,L.defaults(),{seed})).finish();
    assert.equal(f.craft.stop,'');
    worst=Math.max(worst,Math.abs(f.craft.pos[2]-18));
    lat=Math.max(lat,Math.hypot(f.craft.pos[0],f.craft.pos[1]));
  }
  assert.ok(worst<.2 && lat<1);
  pass('seven alternate hover seeds',{seconds:stop/L.RX,throttle:i[3],noiseOff_dz_m:fixed(noiseFreeDrift),maxAbsZ_m:fixed(worst),maxLateral_m:fixed(lat)});
}
{
  const t=L.tape('live',0,L.defaults(),L.init('ground'));
  for(let i=0;i<1200;i++)t.frames.push([0,0,0,i<93?.3785:i<310?.2205:L.hover(),0,0,0]);
  t.changes.push({at:450,profile:L.set(L.defaults(),'roll.p',61)});
  t.ticks=t.frames.length*L.DIV-11;
  const a=new L.Flight(t).finish(),b=new L.Flight(L.validateTape(JSON.parse(JSON.stringify(t)))).finish();
  assert.equal(a.craft.tick,t.ticks);assert.deepEqual(a.craft.pos,b.craft.pos);
  assert.deepEqual(a.trace.blocks,b.trace.blocks);
  assert.ok(a.craft.pos[2]>1.4&&a.craft.pos[2]<1.8);
  assert.throws(()=>L.validateTape({...t,ticks:t.ticks+12}));
  pass('takeoff, one hot event, exact 250 us stop and reload',{height_m:fixed(a.craft.pos[2]-m.floor),tick:t.ticks});
}
{
  const c=fresh(),u=rc.slice();
  c.pos=[0,0,10];
  for(let i=0;i<8800;i++) {
    u[2]=i>800&&i<7800?.62:0;u[3]=L.hover();
    c.step(u);
  }
  assert.equal(c.stop,'');near(Math.hypot(...c.q),1,1e-10);
  const e=L.euler(c.q);
  assert.ok(Math.abs(e[2])>25);
  pass('continuous yaw and unit attitude',{end_deg:e.map(fixed)});
}
{
  const cfg=L.defaults();cfg.pitch.p=190;cfg.pitch.d=0;
  const f=new L.Flight(L.recipe('step',1,cfg)).finish();
  const trace=f.trace,end=trace.length;
  const peak=L.spectrum(trace,12,end,4400);
  assert.ok(peak.hz>=18&&peak.hz<=30);
  // Sample the actual camera optical axis and compare it against the
  // analytic pitch projection at the same instants; do not low-pass.
  const aliases=[];
  for(const fps of [24,30,60,90,120,144]){
    let maxError=0,count=0;
    for(let i=0;i*HZ/fps<end;i++) {
      const row=trace.row(Math.round(i*HZ/fps)),q=Array.from(row.slice(7,11));
      const c=L.camera(Array.from(row.slice(1,4)),q,15);
      const expected=-Math.sin(L.euler(q)[1]*L.RAD)*Math.cos(15*L.RAD)+
        (1-2*(q[1]**2+q[2]**2))*Math.sin(15*L.RAD);
      maxError=Math.max(maxError,Math.abs(c.forward[2]-expected));count++;
    }
    assert.ok(maxError<2e-6);
    aliases.push({fps,count,maxError,folded_Hz:fixed(Math.abs(peak.hz-fps*Math.round(peak.hz/fps)))});
  }
  pass('camera/pose synchronization, expected folding for a narrow line (not measured display refresh)',
    {bodyPeak_Hz:peak.hz,resolution_Hz:peak.df,aliases});
}
{
  for(const g of L.world.beams) {
    assert.equal(L.world.contact(g.x,g.y,g.h/2),'');
    for(const p of g.posts) assert.ok(L.world.contact(p.x,p.y,p.z));
  }
  const ground=fresh();ground.pos[2]=m.floor+.001;ground.vel[2]=-6;ground.step(rc);
  assert.equal(ground.stop,'触地');
  const air=fresh();air.pos[2]=170;air.vel[2]=3;air.step(rc);assert.equal(air.stop,'飞出场地');
  pass('all gate apertures and posts, ground impact, flight bounds');
}
{
  const s=fresh(),u=[0,0,0,L.hover(),0,0,0];
  s.omega[0]=43;s.step(u);assert.equal(s.clipped,true);
  assert.ok(Math.abs(s.fc.output[28])<2010);
  pass('gyro clipping flagged',{raw:fixed(s.fc.output[28])});
}
