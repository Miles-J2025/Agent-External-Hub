// SPDX-License-Identifier: GPL-3.0-or-later
(() => {
  'use strict';
  const L=globalThis.Lab,{clamp}=L;
  const colors={a:'#67dbdf',b:'#ffc452',target:'#dae4ee',red:'#ff937b',violet:'#bd9afc',green:'#9fdf9d'};
  const decimal=(n,d=1)=>Number.isFinite(n)?n.toFixed(d):'—';
  const mmss=t=>Math.floor(t/60).toString().padStart(2,'0')+':'+
    Math.floor(t%60).toString().padStart(2,'0')+'.'+Math.floor(t*10%10);
  const pixelSize=el=>{
    const r=el.getBoundingClientRect(),d=window.devicePixelRatio||1;
    const w=Math.max(1,Math.round(r.width*d)),h=Math.max(1,Math.round(r.height*d));
    if(el.width!==w || el.height!==h) {el.width=w;el.height=h;return true;}
    return false;
  };
  function uiContext(el) {
    const ctx=el.getContext('2d'),d=window.devicePixelRatio||1;
    ctx.setTransform(d,0,0,d,0,0);
    const w=el.width/d,h=el.height/d;
    ctx.clearRect(0,0,w,h);
    return [ctx,w,h];
  }
  function pose(row) {
    return {pos:Array.from(row.slice(1,4)),q:Array.from(row.slice(7,11))};
  }
  function hud(el,views,mode,show=true,sticks=true,guidance=null) {
    const [c,W,H]=uiContext(el),w=W/views.length;
    const small=w<470 || H<330;
    const pad=small?12:22;
    if(views.length>1) {c.fillStyle='#11161b';c.fillRect(w-1,0,2,H);}
    views.forEach(({row,flag,finished,tag,armed,axis},index)=>{
      c.save(); c.translate(index*w,0);
      c.beginPath();c.rect(0,0,w,H);c.clip();
      const text=(str,x,y,size=13,col='#fff',align='left',mono=false)=>{
        c.fillStyle=col;c.textAlign=align;c.textBaseline='middle';
        c.font='600 '+size+'px '+(mono?'Consolas,monospace':'"Segoe UI","Microsoft YaHei",sans-serif');
        c.fillText(str,x,y);
      };
      function line(x0,y0,x1,y1,color='#fff',width=1.5) {
        c.strokeStyle=color;c.lineWidth=width;
        c.beginPath();c.moveTo(x0,y0);c.lineTo(x1,y1);c.stroke();
      }
      const tone=tag==='B'?colors.b:tag==='A'?colors.a:'#fff';
      const chip=(str,x,y,col,align='left')=>{
        c.font='600 12px "Segoe UI","Microsoft YaHei",sans-serif';
        const len=c.measureText(str).width+21;
        const l=align==='left'?x:x-len;
        c.beginPath();c.roundRect(l,y,len,26,5);c.fillStyle='#0c1826bf';c.fill();
        text(str,l+10,y+13,12,col);
        return len;
      };
      if(show || tag) {
        const label=tag?tag+'  '+flag:flag;
        const len=chip(label,pad,pad,tag?tone:armed?colors.green:'#fff');
        if(!small && mode) chip(mode,pad+len+7,pad,'#fff');
        if(row && w>320) chip(mmss(row[0]),w-pad,pad,'#fff','right');
        if(show && tag && row && w>315 && H>230) {
          const angle=L.euler(row.slice(7,11))[axis];
          chip(L.labels[axis]+' '+decimal(angle)+'°   ·   反馈 '+decimal(row[21+axis])+'°/s',
            pad,pad+32,tone);
        }
      }
      if(finished) chip(finished,w/2-45,H*.38,colors.red);
      if(!row || !show) { c.restore();return; }
      // Minimal OSD. The tiny crosshair is screen-fixed, no attitude correction.
      c.shadowColor='#0a1521c0';c.shadowBlur=4;c.shadowOffsetY=1;
      const cx=w/2, cy=H/2;
      line(cx-12,cy,cx-4,cy);line(cx+4,cy,cx+12,cy);line(cx,cy-4,cx,cy+4);
      if(row[47]) text('输出饱和',cx,cy+35,13,'#ffd789','center');
      if(guidance && row[52]<L.world.beams.length && !small) {
        // Project the next gate using the same unmodified rigid camera.
        const g=L.world.beams[row[52]],cam=guidance.camera;
        const d=[g.x-cam.eye[0],g.y-cam.eye[1],g.h+.95-cam.eye[2]];
        const dp=a=>a[0]*d[0]+a[1]*d[1]+a[2]*d[2];
        const depth=dp(cam.forward),side=dp(cam.right);
        const focal=cx/Math.tan(guidance.fov*L.RAD*.5);
        const x=depth>.1?cx+focal*side/depth:side<0?-1:w+1;
        const y=depth>.1?cy-focal*dp(cam.up)/depth:cy;
        const distance=Math.hypot(g.x-row[1],g.y-row[2],g.h*.5-row[3]);
        const label='门 '+String(row[52]+1).padStart(2,'0')+' · '+Math.round(distance)+' m';
        if(distance>2.5) {
          const arrow=x<60?'◀ ':x>w-60?' ▶':y<80?'▲ ':y>H-68?'▼ ':'';
          const px=clamp(x,72,w-72), py=clamp(y-12,72,H-92);
          text(arrow+label,px,py,13,'#fff0aa','center');
          if(!arrow) {line(px-4,py+10,px,py+14,'#ffdd7f',2);line(px,py+14,px+4,py+10,'#ffdd7f',2);}
        }
      }
      const speed=Math.hypot(row[4],row[5],row[6])*3.6;
      const altitude=Math.max(0,row[3]-L.model.floor);
      const y=H-pad;
      if(small) {
        text(decimal(speed,0)+' km/h   '+decimal(altitude)+' m   '+decimal(row[17]*100,0)+'%',pad,y-8,12);
        if(w>280) text('门 '+String(row[52]).padStart(2,'0')+'/12',w-pad,y-8,12,'#fff','right');
      } else {
        text(decimal(speed,0),pad,y-24,30,'white','left',true);
        text('速度  km/h',pad,y-3,11,'#f0f5f8');
        text(decimal(altitude),pad+88,y-24,27,'white','left',true);
        text('高度  m',pad+88,y-3,11,'#f0f5f8');
        text('门  '+String(row[52]).padStart(2,'0')+' / 12',w-pad,y-28,15,'#fff','right');
        text(decimal(row[50])+' V',w-pad,y-5,15,'#fff','right',true);
        text('油门 '+decimal(row[17]*100,1)+'%',cx,sticks&&w>=580?y-59:y-10,12,'white','center');
        if(sticks && w>=580) {
          const rad=22;
          for(const [i,a,b] of [[-1,row[16],2*row[17]-1],[1,row[14],row[15]]]) {
            const x=cx+30*i,yp=y-rad;
            c.beginPath();c.roundRect(x-rad,yp-rad,2*rad,2*rad,7);
            c.fillStyle='#10213080';c.fill();c.strokeStyle='#fff9';c.lineWidth=1;c.stroke();
            line(x-rad,yp,x+rad,yp,'#fff5',1);line(x,yp-rad,x,yp+rad,'#fff5',1);
            c.beginPath();c.arc(x+a*18,yp-b*18,3.6,0,Math.PI*2);c.fillStyle=colors.b;c.fill();
          }
        }
      }
      c.restore();
    });
  }
  function series(mode,a,tA,tB,pick) {
    const c=colors,t=pick==='b'&&tB?tB:tA;
    const line=(i,label,color,trace=t)=>({i,label,color,trace});
    switch(mode) {
      case 'track': {
        const s=[line(18+a,'目标',c.target,tA),line(21+a,tB?'A 陀螺仪':'陀螺仪',c.a,tA)];
        if(tB) s.push(line(21+a,'B 陀螺仪',c.b,tB));
        return s;
      }
      case 'error': return tB?[line(24+a,'A 误差',c.a,tA),line(24+a,'B 误差',c.b,tB)]:[line(24+a,'目标 − 反馈',c.a)];
      case 'pid': return [line(27+a,'P',c.a),line(30+a,'I',c.green),line(33+a,'D',c.red),line(36+a,'FF',c.b)];
      case 'motor': return [line(39,'M1',c.a),line(40,'M2',c.b),line(41,'M3',c.green),line(42,'M4',c.violet)];
      case 'input': return [line(14,'横滚',c.a),line(15,'俯仰',c.b),line(16,'偏航',c.red),line(17,'油门',c.green)];
      case 'pose': return [line(-1,'横滚',c.a),line(-2,'俯仰',c.b),line(-3,'偏航',c.red)];
      case 'gyro': case 'fft':return [line(53+a,'原始',c.red),line(21+a,'滤后',c.a),line(11+a,'机体',c.b)];
    }
  }
  const unit={track:'°/s',error:'°/s',pid:'BF',motor:'占空比',input:'杆量',pose:'°',gyro:'°/s',fft:'°/s'};
  const value=(t,n,i)=>i<0?L.euler(t.row(n).subarray(7,11))[-i-1]:t.value(n,i);
  class Plot {
    constructor(canvas,legend) {
      this.canvas=canvas;this.legend=legend;this.last='';
    }
    pointer(e) {
      const r=this.canvas.getBoundingClientRect();
      return this.left+clamp((e.clientX-r.x-46)/Math.max(1,r.width-58),0,1)*(this.right-this.left);
    }
    draw(mode,a,tA,tB,pick,time,zoom,realTime,dualTarget=false) {
      const [ctx,W,H]=uiContext(this.canvas);
      if(!tA?.length || W<100 || H<60) {this.legend.textContent='';this.last='';return;}
      const s=series(mode,a,tA,tB,pick);
      if(mode==='track' && tB && dualTarget) {
        s[0].label='A 目标';s.push({i:18+a,label:'B 目标',color:colors.violet,trace:tB});
      }
      const t=pick==='b'&&tB?tB:tA;
      const legend=s.map(l=>'<span><i style="background:'+l.color+'"></i>'+l.label+'</span>').join('');
      if(legend!==this.last) {this.legend.innerHTML=legend;this.last=legend;}
      const fft=mode==='fft';
      const end=Math.max(tA.length/tA.rate,tB?tB.length/tB.rate:0);
      const range=realTime?(zoom||2):zoom||end;
      const min=realTime?Math.max(0,end-range):clamp(time-range/2,0,Math.max(end-range,0));
      this.left=fft?0:min;this.right=fft?450:min+Math.max(range,.01);
      const x0=46,y0=11,x1=W-12,y1=H-21;
      const tx=x=>x0+(x-this.left)/(this.right-this.left)*(x1-x0);
      let max=mode==='input'||mode==='motor'?1:mode==='pose'?180:0;
      const limit=Math.max(2,Math.round(x1-x0));
      for(const l of s) {
        const tr=l.trace;
        l.points=[];
        if(fft) {
          const spec=L.spectrum(tr,l.i,clamp(Math.round(time*tr.rate)+1,tr.first,tr.length));
          if(!spec) continue;
          for(let i=1;i<spec.amp.length && i*spec.df<=450;i++) {
            const v=spec.amp[i];max=Math.max(max,v);l.points.push(tx(i*spec.df),v);
          }
        } else {
          const lo=Math.max(tr.first,Math.floor(this.left*tr.rate));
          const hi=Math.min(tr.length,Math.ceil(this.right*tr.rate));
          const step=Math.max(1,Math.ceil((hi-lo)/limit));
          for(let i=lo;i<hi;i+=step) {
            let low=Infinity,high=-Infinity,jLow=i,jHigh=i;
            for(let j=i;j<Math.min(hi,i+step);j++) {
              const v=value(tr,j,l.i);
              if(v<low){low=v;jLow=j;}
              if(v>high){high=v;jHigh=j;}
            }
            max=Math.max(max,Math.abs(low),Math.abs(high));
            if(jHigh<jLow) l.points.push(tx(jHigh/tr.rate),high);
            l.points.push(tx(jLow/tr.rate),low);
            if(jHigh>jLow) l.points.push(tx(jHigh/tr.rate),high);
          }
        }
      }
      const top=['input','motor','pose'].includes(mode)?max:Math.max(.1,max*1.11);
      const bottom=fft||mode==='motor'?0:-top;
      const ty=v=>y1-(v-bottom)/(top-bottom)*(y1-y0);
      ctx.font='11px Consolas,monospace';
      const grid=(x,y,a,b,c='#29343e',width=1)=>{
        ctx.strokeStyle=c;ctx.lineWidth=width;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(a,b);ctx.stroke();
      };
      ctx.textAlign='right';ctx.fillStyle='#aab5c2';
      for(let i=0;i<5;i++) {
        const v=bottom+(top-bottom)*i/4,y=ty(v);
        grid(x0,y,x1,y,v===0?'#445360':'#29343e');
        ctx.fillText(decimal(v,top<2?2:top<20?1:0),x0-7,y+4);
      }
      const nx=Math.max(2,Math.min(8,Math.floor(W/75)));
      for(let i=0;i<=nx;i++) {
        const v=this.left+(this.right-this.left)*i/nx,x=tx(v);
        grid(x,y0,x,y1);
        ctx.textAlign=i===nx?'right':i?'center':'left';
        ctx.fillText(decimal(v,fft?0:range<1?3:2)+(i===nx?(fft?' Hz':' s'):''),x,H-4);
      }
      if(mode==='motor') {
        ctx.fillStyle='#ff66465c';
        for(let i=Math.max(t.first,Math.floor(this.left*t.rate));i<Math.min(t.length,this.right*t.rate);i++)
          if(t.value(i,47)) ctx.fillRect(tx(i/t.rate),y0,1,6);
      }
      for(const l of s) {
        ctx.strokeStyle=l.color;ctx.lineWidth=l.i===18+a?1.3:1.55;
        ctx.setLineDash(l.i===18+a?[5,4]:[]);ctx.beginPath();
        for(let j=0;j<l.points.length;j+=2) ctx.lineTo(l.points[j],ty(l.points[j+1]));
        ctx.stroke();
      }
      ctx.setLineDash([]);
      if(!fft) grid(tx(time),y0,tx(time),y1,'#f0f4f7a0',1.3);
      else if(!s[0].points.length) {
        ctx.fillStyle='#ccd3da';ctx.textAlign='center';ctx.fillText('至少需要 256 个采样点',W/2,H/2);
      }
      return unit[mode];
    }
  }

  // Synthesised sound follows actual shaft speed, never the sticks.
  class MotorSound {
    constructor(){this.on=false;this.channels=[];}
    async toggle(){
      if(!this.ac) {
        this.ac=new AudioContext();
        this.master=this.ac.createGain();this.master.gain.value=0;
        this.master.connect(this.ac.destination);
        for(let i=0;i<4;i++) {
          const v=this.ac.createOscillator();v.type=i%2?'triangle':'sine';
          v.connect(this.master);v.start();this.channels.push(v);
        }
      }
      if(this.ac.state!=='running') await this.ac.resume();
      this.on=!this.on;
      if(!this.on)this.update(null);
      return this.on;
    }
    update(row) {
      if(!this.ac) return;
      const t=this.ac.currentTime;
      const level=this.on && row?.[43]>100?.011:0;
      this.master.gain.setTargetAtTime(level,t,.02);
      if(level) this.channels.forEach((v,i)=>v.frequency.setTargetAtTime(row[43+i]/60*(i%2?1:3),t,.01));
    }
  }
  Object.assign(L,{decimal,pixelSize,pose,hud,Plot,MotorSound});
})();
