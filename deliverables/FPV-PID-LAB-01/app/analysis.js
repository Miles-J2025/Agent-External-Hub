// SPDX-License-Identifier: GPL-3.0-or-later
(() => {
  'use strict';
  const L=globalThis.Lab;
  // The transform never estimates frequency from the video frame cadence.
  function spectrum(trace,col,end=trace.length,earliest=trace.first) {
    const max=Math.min(4096,end-Math.max(earliest,trace.first));
    if(max<256) return null;
    const n=2**Math.floor(Math.log2(max));
    const re=new Float64Array(n), im=new Float64Array(n);
    let dc=0;
    for(let i=0;i<n;i++) dc+=trace.value(end-n+i,col)/n;
    for(let i=0;i<n;i++) {
      const v=trace.value(end-n+i,col)-dc;
      re[i]=v*(.5-.5*Math.cos(2*Math.PI*i/(n-1)));
    }
    for(let i=1,j=0;i<n;i++) {
      let k=n>>1;
      while(j&k) {j^=k;k>>=1;}
      j^=k;
      if(i<j) [re[i],re[j]]=[re[j],re[i]];
    }
    for(let len=2;len<=n;len*=2) {
      for(let j=0;j<len/2;j++) {
        const a=-2*Math.PI*j/len, c=Math.cos(a),s=Math.sin(a);
        for(let k=j;k<n;k+=len) {
          const q=k+len/2,x=c*re[q]-s*im[q],y=c*im[q]+s*re[q];
          re[q]=re[k]-x; im[q]=im[k]-y;
          re[k]+=x; im[k]+=y;
        }
      }
    }
    const df=trace.rate/n;
    const amp=new Float64Array(n/2);
    let total=0,peak=0;
    for(let i=1;i<n/2;i++) {
      amp[i]=4*Math.hypot(re[i],im[i])/(n-1);
      if(i*df>=12 && i*df<=Math.min(450,trace.rate*.45)) {
        if(amp[i]>amp[peak]) peak=i;
        total+=amp[i]**2;
      }
    }
    const strong=amp[peak]>=.35 && amp[peak]**2>.035*total;
    return {amp,df,n,hz:strong?peak*df:null,level:amp[peak]};
  }
  function stats(flight,a=flight.record.axis) {
    const t=flight.trace, rate=t.rate, n=t.length, name=flight.record.name;
    if(!n) return {};
    const val=(i,col)=>t.value(i,col);
    const at=s=>Math.round(s*rate);
    const cmd=18+a, gyro=21+a, body=11+a;
    function mean(b,e,fn) {
      if(b<t.first || e>n || e<=b) return null;
      let sum=0;
      for(let i=b;i<e;i++) sum+=fn(i);
      return sum/(e-b);
    }
    const rms=(b,e,fn)=>{
      const v=mean(b,e,i=>fn(i)**2);
      return v===null ? null : Math.sqrt(v);
    };
    const full=t.first===0;
    const result={
      duration:n/rate, axis:a, stop:flight.craft.stop,
      error:rms(t.first,n,i=>val(i,cmd)-val(i,gyro)),
      sat:100*mean(t.first,n,i=>val(i,47)),clip:100*mean(t.first,n,i=>val(i,62)),
      sensor:rms(t.first,n,i=>val(i,gyro)-val(i,body)),
      overshoot:null, rebound:null, steady:null, delay:null, hz:null, target:null
    };
    if(name==='step' && a===flight.record.axis && full && n>=at(1.22)) {
      const ref=mean(at(.78),at(.9),i=>val(i,cmd));
      if(ref>5) {
        result.target=ref;
        let peak=-Infinity,back=0,sp50=null,y50=null;
        for(let i=at(.5);i<at(.9);i++) {
          const v=val(i,gyro);
          if(sp50===null && val(i,cmd)>=ref/2) sp50=i;
          if(y50===null && v>=ref/2) y50=i;
          peak=Math.max(peak,v);
        }
        for(let i=at(.9);i<at(1.22);i++) back=Math.max(back,-val(i,gyro));
        result.overshoot=Math.max(0,(peak/ref-1)*100);
        result.rebound=back;
        result.steady=mean(at(.78),at(.9),i=>Math.abs(val(i,cmd)-val(i,gyro)));
        if(y50!==null && sp50!==null) result.delay=1000*(y50-sp50)/rate;
      }
    }
    if(name==='load' && a===flight.record.axis && full) {
      result.steady=mean(at(1.4),at(1.7),i=>Math.abs(val(i,cmd)-val(i,gyro)));
    }
    if(name==='sweep' && a===flight.record.axis && full && n>=at(4.1)) {
      // Aggregate delay over the chirp. This is not group delay at one frequency.
      let best=.15;
      for(let d=0;d<=at(.08);d++) {
        let xx=0,yy=0,xy=0;
        for(let i=at(.55);i<at(4);i+=4) {
          const x=val(i,cmd),y=val(i+d,gyro);
          xx+=x*x;yy+=y*y;xy+=x*y;
        }
        const c=xy/Math.sqrt(xx*yy||1);
        if(c>best) {best=c;result.delay=1000*d/rate;}
      }
    }
    // A peak is only reported for neutral-tail tests, and only from
    // body truth. A gyro line by itself need not be a rigid-body motion.
    if(['step','load','hover'].includes(name) && !result.stop && full && n>=at(2)) {
      const spec=spectrum(t,body,n,at(name==='load'?1.9:name==='step'?1.1:0));
      result.hz=spec?.hz??null;
    }
    return result;
  }
  Object.assign(L,{spectrum,stats});
})();
