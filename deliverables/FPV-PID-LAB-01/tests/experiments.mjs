// SPDX-License-Identifier: GPL-3.0-or-later
import L from '../tools/engine.mjs';
import '../app/course.js';
import { writeFileSync,mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';

const out=resolve(process.argv[2]||'evidence');
mkdirSync(out,{recursive:true});
const results=[];
const rawHash=frames=>createHash('sha256').update(JSON.stringify(frames)).digest('hex').slice(0,16);
const fmt=v=>typeof v==='number'?Number(v.toFixed(6)):v;
function experiment(name,a,tests,initial={}) {
  const base=L.defaults();
  if(initial.fixedD===0) base[L.AXES[a]].d=0;
  const t=L.recipe(name,a,base,initial),id=rawHash(t.frames);
  let ref;
  for(const key of ['default',...tests]) {
    const cfg=structuredClone(base);
    if(key!=='default') {
      const [path,value]=key.split('=');
      L.set(cfg,path.includes('.')?path:path.startsWith('axis:')?L.AXES[a]+'.'+path.slice(5):path,Number(value));
    }
    const record=key==='default'?t:L.comparison(t,cfg).b;
    const flight=new L.Flight(record).finish(),tr=flight.trace;
    const score=L.stats(flight,a);
    assert.equal(rawHash(record.frames),id);
    assert.ok(flight.craft.stop!=='数值保护');
    let peakD=0,peakF=0,minV=100,maxMix=0,peakRate=0,imuRms=0,actualSq=0;
    for(let i=0;i<tr.length;i++) {
      peakD=Math.max(peakD,Math.abs(tr.value(i,33+a)));
      peakF=Math.max(peakF,Math.abs(tr.value(i,36+a)));
      minV=Math.min(minV,tr.value(i,50));maxMix=Math.max(maxMix,tr.value(i,48));
      peakRate=Math.max(peakRate,Math.abs(tr.value(i,11+a)));
      imuRms+=(tr.value(i,53+a)-tr.value(i,11+a))**2;
      actualSq+=(tr.value(i,18+a)-tr.value(i,11+a))**2;
    }
    const row={test:name,axis:L.AXES[a],base_D:base[L.AXES[a]].d,change:key,seed:record.initial.seed,noise:record.initial.noise,
      mode195:record.initial.resonance,amplitude:initial.amount??1,tapeSHA16:id,seconds:score.duration,
      end:score.stop||'complete',gates:flight.craft.gate,target_dps:score.target,overshoot_pct:score.overshoot,
      rebound_dps:score.rebound,steady_MAE_dps:score.steady,delay_ms:score.delay,body_peak_Hz:score.hz,
      track_RMSE_dps:score.error,truth_RMSE_dps:Math.sqrt(actualSq/tr.length),
      raw_residual_RMS_dps:Math.sqrt(imuRms/tr.length),filtered_residual_RMS_dps:score.sensor,
      saturated_pct:score.sat,clipped_pct:score.clip,peak_D:peakD,peak_F:peakF,
      min_voltage_V:minV,max_mix:maxMix,peak_body_dps:peakRate};
    results.push(row);
    if(key==='default')ref=row;
    if(name==='step' && key==='axis:ff=0')assert.equal(row.peak_F,0);
    if(name==='step' && key==='axis:d=0')assert.equal(row.peak_D,0);
    if(name==='load' && key==='axis:i=0')assert.ok(row.steady_MAE_dps>ref.steady_MAE_dps);
    if(name==='course' && key==='default')assert.equal(row.gates,12);
    if(initial.fixedD===0 && key==='axis:p=190') {
      assert.ok(row.body_peak_Hz>12 && row.body_peak_Hz<100);
      writeFileSync(resolve(out,'oscillation.json'),JSON.stringify({record:t,compare:cfg})+'\n');
    }
    if(name==='step' && a===1 && key==='axis:d=0' && !initial.resonance) {
      writeFileSync(resolve(out,'rebound.json'),JSON.stringify({record:t,compare:cfg})+'\n');
      const sample=['t_s,sp,A_gyro,B_gyro,A_body,B_body,A_D,B_D'];
      const base=new L.Flight(t).finish().trace;
      for(let i=0;i<tr.length;i+=16)
        sample.push([i/tr.rate,tr.value(i,19),base.value(i,22),tr.value(i,22),base.value(i,12),
          tr.value(i,12),base.value(i,34),tr.value(i,34)].map(fmt).join(','));
      writeFileSync(resolve(out,'rebound.csv'),sample.join('\n')+'\n');
    }
  }
  console.log('PASS',name,L.AXES[a],tests.length+1,'trials',id);
}
for(let a=0;a<3;a++) {
  const d=L.defaults()[L.AXES[a]].d;
  experiment('step',a,['axis:p=12','axis:p=100','axis:p=190',
    ...(d?['axis:d=0','axis:d=15','axis:d=85','axis:dMin=0']:['axis:d=12','axis:d=40']),
    'axis:ff=0','axis:ff=350','gyroHz=30','dHz=35','axis:max=920','axis:expo=55']);
  experiment('load',a,['axis:i=0','axis:i=30','axis:i=150']);
  experiment('sweep',a,['axis:ff=0','axis:ff=220','gyroHz=30','dHz=30']);
}
experiment('punch',0,['tpa=0','tpa=90','tpaPD=1','breakUs=1820']);
experiment('step',1,['rpm=0','notch=3','gyroHz=80','dHz=45'],{noise:3,resonance:4});
experiment('step',1,['axis:p=190','axis:d=0','axis:ff=750'],{amount:2,resonance:2});
experiment('step',1,['axis:p=100','axis:p=130','axis:p=160','axis:p=190'],{fixedD:0});
experiment('course',1,['axis:p=12','axis:p=90']);
const head=Object.keys(results[0]);
writeFileSync(resolve(out,'experiments.csv'),[head.join(','),...results.map(row=>head.map(k=>fmt(row[k])).join(','))].join('\n')+'\n');
console.log('PASS total',results.length,'trajectories');
