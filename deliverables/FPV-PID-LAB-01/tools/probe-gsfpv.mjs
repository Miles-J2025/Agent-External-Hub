// Headless comparison only: run with the reviewed ShramkoGSFPV 2c38ba59 tree.
import { readFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
const root=resolve(process.argv[2],'packages');
const url=name=>pathToFileURL(resolve(root,name)).href;
registerHooks({resolve(name,info,next){
  if(name.startsWith('./') && !name.endsWith('.ts')) return next(name+'.ts',info);
  return next(name,info);
}});
const {Sim,S}=await import(url('sim-core/src/sim.ts'));
const {compileParams}=await import(url('sim-core/src/params.ts'));
const {parseEdgeTxReport}=await import(url('input/src/edgetx.ts'));
const preset=JSON.parse(readFileSync(resolve(root,'sim-core/presets/nazgulf5v3-6s.json'),'utf8'));
const data=new DataView(new ArrayBuffer(20));
for(let i=0;i<8;i++) data.setUint16(3+2*i,256*i,true);
data.setUint8(2,128);
const hid={axes:[],buttons:0};
assert.ok(parseEdgeTxReport(data,hid));assert.equal(hid.buttons,1<<23);
function run(stick){
  const s=new Sim(compileParams(preset),null);
  s.reset(0,20,0,0,{soc:1});
  s.setChannels([0,0,-1,0,-1,-1,0,0]);s.step();
  s.setChannels([0,0,-1,0,1,-1,0,0]);s.step();
  assert.ok(s.armed);
  const digest=createHash('sha256');
  let roll=0;
  for(let i=0;i<700;i++){
    s.setChannels([i>=200 && i<500?stick:0,0,-.48,0,1,-1,0,0]);s.step();
    assert.ok(s.s.every(Number.isFinite));
    digest.update(s.s);
    if(i===249)roll=-s.s[S.wz]*180/Math.PI;
  }
  return {ticks:s.tick,roll250dps:roll,sha256:digest.digest('hex')};
}
const base=run(.35),again=run(.35),center=run(0);
assert.deepEqual(base,again);assert.notEqual(base.sha256,center.sha256);
console.log(JSON.stringify({preset:'nazgulf5v3-6s',hid,base,again,center},null,2));
