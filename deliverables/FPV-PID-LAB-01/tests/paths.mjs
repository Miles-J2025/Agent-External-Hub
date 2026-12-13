// SPDX-License-Identifier: GPL-3.0-or-later
// Controller-only excitation: replay identical gyro, rotor, cell and RC
// samples. A change to a setting must affect the expected BF signal, not
// only the profile reader or a display label.
import L from '../tools/engine.mjs';
import assert from 'node:assert/strict';
const profile=L.defaults();
profile.yaw.d=18; // stock yaw D=0 gates d_min completely
profile.yaw.dMin=8;
const n=4200;
const input=Array.from({length:n},(_,i)=>{
  const t=i/L.HZ;
  const axis=(k)=>35*Math.sin(2*Math.PI*t*(k+1)*3)+12*Math.sin(t*2*Math.PI*208)+3*Math.cos(641*t);
  const stick=k=>.42*Math.sin(t*2*Math.PI*(k+2));
  return [axis(0),axis(1),axis(2),stick(0),stick(1),stick(2),t<.45?.28:.79,
    208,210,211,214,4.01];
});
function response(config) {
  const f=new L.Controller(config),x=new Float32Array(n*32);
  for(let i=0;i<n;i++) {
    f.input.set(input[i]);f.e.lab_step();
    x.set(f.output,i*32);
  }
  assert.ok(x.every(Number.isFinite));
  return x;
}
const baseline=response(profile);
const edits={p:10,i:1,d:4,ff:30,dMin:2,center:50,max:1050,expo:60,gyroHz:35,dHz:150,
             tpa:0,breakUs:1900,tpaPD:1,rpm:0,notch:3};
const signals={p:10,i:13,d:16,ff:19,dMin:16,center:4,max:4,expo:4,
               gyroHz:7,dHz:16,tpa:26,breakUs:26,tpaPD:10,rpm:7,notch:7};
console.log('parameter,base,edit,first_tick,max_output_delta');
for(const key of L.paths) {
  const [a,b]=key.split('.'), k=b||a;
  const col=signals[k]+(b?L.AXES.indexOf(a):0);
  const v=edits[k],test=response(L.set(structuredClone(profile),key,v));
  let first=-1,peak=0;
  assert.notEqual(v,L.get(profile,key));
  for(let i=0;i<n;i++) {
    const j=i*32+col,d=Math.abs(test[j]-baseline[j]);
    if(d>1e-6 && first<0)first=i;
    peak=Math.max(peak,d);
  }
  assert.ok(first>=0,key+' did not change the expected term');
  console.log([key,L.get(profile,key),v,first,peak.toFixed(7)].join(','));
}
