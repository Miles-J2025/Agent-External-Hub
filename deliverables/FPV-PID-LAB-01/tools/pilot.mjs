// SPDX-License-Identifier: GPL-3.0-or-later
// Offline stick pilot. Generates ONE immutable tape with the factory lab
// profile. The released player only feeds the four recorded stick channels.
// No autopilot or correction is present during playback or in A/B.
import Lab from './engine.mjs';
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
const {clamp,model:m,world,DEG,RAD,HZ}=Lab;
const norm=v=>Math.hypot(...v);
const unit=v=>v.map(x=>x/(norm(v)||1));
const scale=(v,k)=>v.map(x=>x*k);
const sub=(a,b)=>a.map((x,i)=>x-b[i]);
const add=(a,b)=>a.map((x,i)=>x+b[i]);
const cross=([x,y,z],[a,b,c])=>[y*c-z*b,z*a-x*c,x*b-y*a];
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const profile=Lab.defaults();
// Quintic segments interpolate position, velocity and acceleration.
const points=[
  [0,0,0,m.floor,0,0,0,0,0,0],
  [1.5,1,0,1.75,2.7,0,0,4.2,0,0],
  [3.32,13,0,1.74,9.8,0,0,2,0,0],
  [5.05,32,0,1.62,12,0,0,1.0,0,0],
  [6.8,54,0,2.2,13,0,.42,0,0,0],
  [8.83,80,0,2.38,12.3,-.35,.05,-.8,-1.9,0],
  [11.22,105,-8,2.5,7.6,-6.2,.15,-2.6,-3.7,0],
  [13.5,113,-27,2.55,-1.5,-9,0,-5,2,0],
  [15,104,-37,2.1,-8.6,-4.3,-.2,-3,4,0],
  [16,95,-40,2.1,-9.6,-1.7,.2,-1,3,0],
  [18.5,68,-36,1.85,-11,-.4,-.3,0,-5.2,0],
  [20.95,42,-44,1.9,-10.7,-.1,.3,-.3,5.5,0],
  [23.48,15,-38,2.4,-10.8,2.85,.05,.3,-1,0],
  [25.96,-9,-33,2.5,-7.3,3.9,.3,2.1,2.6,0],
  [28.53,-19,-14,2.5,2.5,9,0,4,-1,0],
  [31.45,0,0,2.05,9,0,0,0,0,0],
  [32.88,13,0,1.7,9,0,0,0,0,0]
];
function path(t) {
  const i=clamp(points.findIndex(p=>p[0]>=t),1,points.length-1);
  const a=points[i-1],b=points[i], duration=b[0]-a[0],u=clamp((t-a[0])/duration,0,1);
  const vs=[[],[],[]];
  for(let k=1;k<4;k++) {
    const c0=a[k],c1=duration*a[k+3],c2=.5*duration**2*a[k+6];
    const d=b[k]-c0-c1-c2,e=duration*b[k+3]-c1-2*c2,f=b[k+6]*duration**2-2*c2;
    const c3=10*d-4*e+.5*f,c4=-15*d+7*e-f,c5=6*d-3*e+.5*f;
    vs[0].push(c0+c1*u+c2*u**2+c3*u**3+c4*u**4+c5*u**5);
    vs[1].push((c1+2*c2*u+3*c3*u**2+4*c4*u**3+5*c5*u**4)/duration);
    vs[2].push((2*c2+6*c3*u+12*c4*u**2+20*c5*u**3)/duration**2);
  }
  return vs;
}
function invert(rate,axis) {
  const {center,max,expo}=profile[axis];
  let a=0,b=1;
  for(let i=0;i<16;i++) {
    const mid=(a+b)/2;
    const r=center*mid+(max-center)*mid*(mid**5*expo/100+mid*(1-expo/100));
    if(r>Math.abs(rate)) b=mid;else a=mid;
  }
  return (a+b)*.5*Math.sign(rate);
}
const craft=new Lab.Craft(profile,Lab.init('ground'));
const code=[], hold=4;
let lastH=[1,0,0], prev=0;
function steer(t) {
  const [p,v,a]=path(t+.03);
  const R=Lab.axes(craft.q);
  if(Math.hypot(v[0],v[1])>1) lastH=unit([v[0],v[1],0]);
  let accel=add(a,add(scale(sub(p,craft.pos),5),scale(sub(v,craft.vel),3.7)));
  accel[2]+=m.gravity;
  for(let i=0;i<3;i++) {
    const speed=dot(craft.vel,R[i]);
    accel=add(accel,scale(R[i],speed*(m.linearDrag+m.drag[i]*Math.abs(speed))/m.mass));
  }
  const z=unit(accel), y=unit(cross(z,lastH)), x=cross(y,z);
  const err=scale(add(add(cross(R[0],x),cross(R[1],y)),cross(R[2],z)),.5);
  const desired=R.map((v,i)=>dot(err,v)*[11,11,-7][i]*DEG);
  const rotor=Math.sqrt(m.mass*norm(accel)/(4*m.thrustN));
  const duty=rotor*(1+m.loadCurve*rotor)/(1+m.loadCurve)*m.volts/craft.voltage;
  const throttle=.05+.95*(duty-m.rpmIdle)/(1-m.rpmIdle);
  return desired.map((d,i)=>invert(d,Lab.AXES[i])).concat(clamp(throttle,0,1));
}
for(let frame=0;frame<32*Lab.RX && !craft.stop;frame+=hold) {
  const t=frame/Lab.RX,rc=steer(t).map(v=>Math.round(v*10000));
  code.push(...rc);
  const input=rc.map(v=>v/10000).concat(0,0,0);
  for(let k=0;k<Lab.DIV*hold && !craft.stop;k++) craft.step(input);
  if(frame%250===0 || prev!==craft.gate || craft.stop) {
    console.log(t,craft.gate,...[...craft.pos,...Lab.euler(craft.q),...input.slice(0,4)].map(v=>v.toFixed(2)),craft.stop);
    prev=craft.gate;
  }
}
if(craft.stop || craft.gate!==world.beams.length) throw Error('Course incomplete');
const output=Buffer.alloc(code.length*2);
code.forEach((v,i)=>output.writeInt16LE(v,i*2));
writeFileSync(fileURLToPath(new URL('../app/course.js',import.meta.url)),
  '// Generated stick tape. Source: tools/pilot.mjs. 4 × int16 LE, 16 ms, divide by 10000.\n'+
  'globalThis.COURSE = "'+output.toString('base64')+'";\n');
