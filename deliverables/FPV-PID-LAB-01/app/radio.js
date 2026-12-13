// SPDX-License-Identifier: GPL-3.0-or-later
// Read-only control paths. No serial or USB output reports are used.
(() => {
  'use strict';
  const L=globalThis.Lab, {clamp}=L;
  const validAxis=v=>Number.isFinite(v) && v>=-1.01 && v<=1.01;
  // EdgeTX v2.11 Classic: CH9..32 LSB first, then CH1..8 as uint16 LE.
  // HID reports delivered by WebHID exclude a descriptor's report ID.
  function classic(view) {
    if(!(view instanceof DataView) || ![19,20].includes(view.byteLength)) return null;
    const axes=[], buttons=[];
    for(let i=0;i<8;i++) {
      const v=view.getUint16(3+2*i,true);
      if(v>2048) return null;
      axes.push((v-1024)/1024);
    }
    for(let i=0;i<24;i++) buttons.push(!!(view.getUint8(i>>3)&(1<<(i%8))));
    return {axes,buttons};
  }
  function gamepad(gp) {
    if(!gp?.connected || gp.axes.length<4 || !gp.axes.every(validAxis)) return null;
    return {axes:Array.from(gp.axes,x=>clamp(x,-1,1)),buttons:Array.from(gp.buttons,b=>!!b.pressed)};
  }
  const newMap=()=>({
    axes:[0,1,3,2], reverse:[false,false,false,false],
    center:[0,0,0,0], lo:[-1,-1,-1,-1], hi:[1,1,1,1],
    dead:.025, arm:'key',armReverse:false
  });
  function checked(map,raw) {
    const {axes,reverse,center,lo,hi,dead,arm,armReverse}=map;
    if(!raw || ![axes,reverse,center,lo,hi].every(a=>Array.isArray(a)&&a.length===4) ||
       new Set(axes).size!==4 || !axes.every(i=>Number.isInteger(i)&&i>=0&&i<raw.axes.length) ||
       ![...center,...lo,...hi].every(validAxis) || !reverse.every(b=>typeof b==='boolean') ||
       !Number.isFinite(dead) || dead<0 || dead>.2 || typeof armReverse!=='boolean')
      throw Error('请选择四个不同的有效轴，并检查死区');
    if(arm!=='key') {
      if(typeof arm!=='string' || !/^[ab]\d{1,2}$/.test(arm)) throw Error('无效的 ARM 设置');
      const i=Number(arm.slice(1));
      if(arm.startsWith('b')?i>=raw.buttons.length:i>=raw.axes.length||axes.includes(i))
        throw Error('请把 ARM 设为独立开关，或使用空格键');
    }
    for(let i=0;i<4;i++) {
      if(hi[i]-lo[i]<.7 || i<3 && (center[i]-lo[i]<.2 || hi[i]-center[i]<.2))
        throw Error((L.labels[i]??'油门')+'行程不足，请推到两端并重新校准');
    }
    return {axes:[...axes],reverse:[...reverse],center:[...center],
      lo:[...lo],hi:[...hi],dead,arm,armReverse};
  }
  function decode(map,raw) {
    if(!raw) return null;
    const rc=[];
    for(let i=0;i<4;i++) {
      const u=raw.axes[map.axes[i]],c=map.center[i],d=map.dead;
      if(!validAxis(u)) return null;
      if(i===3) {
        const v=clamp((u-map.lo[i])/(map.hi[i]-map.lo[i]),0,1);
        rc.push(map.reverse[i]?1-v:v);
      } else {
        const v=(u-c)/(u>=c ? map.hi[i]-c : c-map.lo[i]);
        rc.push((map.reverse[i]?-1:1)*Math.sign(v)*clamp((Math.abs(v)-d)/(1-d),0,1));
      }
    }
    let arm=null;
    if(map.arm!=='key') {
      const j=Number(map.arm.slice(1));
      if(map.arm[0]==='a') {
        if(!validAxis(raw.axes[j])) return null;
        arm=raw.axes[j]*(map.armReverse?-1:1)>.45;
      } else {
        if(typeof raw.buttons[j]!=='boolean') return null;
        arm=raw.buttons[j]!==map.armReverse;
      }
    }
    return rc.every(Number.isFinite)?{rc,arm}:null;
  }
  class Calibration {
    constructor(raw) {
      this.center=raw.axes.slice();
      this.lo=raw.axes.slice();
      this.hi=raw.axes.slice();
    }
    update(raw) {
      if(!raw || raw.axes.length!==this.lo.length) throw Error('设备已变更，请重试');
      raw.axes.forEach((v,i)=>{
        this.lo[i]=Math.min(v,this.lo[i]);this.hi[i]=Math.max(v,this.hi[i]);
      });
    }
    finish(map,raw) {
      const result={...map};
      for(const name of ['center','lo','hi']) result[name]=map.axes.map(i=>this[name][i]);
      return checked(result,raw);
    }
    detect(raw) {
      const diffs=raw.axes.map((v,i)=>[Math.abs(v-this.center[i]),i]).sort((a,b)=>b[0]-a[0]);
      if(diffs[0][0]>.44 && diffs[0][0]>diffs[1][0]+.22) return diffs[0][1];
      return null;
    }
  }
  // A valid ARM edge must follow a seen LOW. Removing and reinserting
  // the same controller can never carry an old edge across the gap.
  class Interlock {
    constructor() { this.reset(); }
    reset() { this.armed=false;this.wasLow=false; }
    update(frame,manual=false) {
      if(!frame) { const lost=this.armed;this.reset();return lost?'lost':''; }
      if(frame.arm===false) {
        const fall=this.armed;
        this.reset(); this.wasLow=true;return fall?'off':'';
      }
      if(manual && this.armed) {this.reset();return 'off';}
      if(!this.armed && (manual && frame.arm===null || frame.arm===true && this.wasLow)) {
        this.wasLow=false;
        if(frame.rc[3]>.05) return 'high';
        this.armed=true;return 'on';
      }
      return '';
    }
  }
  class Radio {
    constructor() {
      this.hid=null;this.latest=null;this.lastAt=-Infinity;this.bad=0;
      this.source='keys';this.map=newMap();
      this.keyFlags=new Set();this.keyRC=[0,0,0,0];
      this.pads=()=>{try{return Array.from(navigator.getGamepads?.()??[]).filter(g=>g?.connected);}
        catch {return [];}};
    }
    invalidate() { this.latest=null; this.lastAt=-Infinity; }
    async connect() {
      if(!navigator.hid) throw Error('此环境没有 WebHID，请用 Edge / Chrome 本地启动，或改用系统手柄');
      const [dev]=await navigator.hid.requestDevice({filters:[
        {usagePage:1,usage:4},{usagePage:1,usage:5},{usagePage:1,usage:8}
      ]});
      if(!dev) return false;
      if(!dev.opened) await dev.open();
      if(this.hid && this.hid!==dev) await this.disconnect();
      this.hid=dev;
      this.invalidate();
      dev.oninputreport=e=>{
        if(dev!==this.hid) return;
        const result=classic(e.data);
        if(result) { this.latest=result; this.lastAt=performance.now();this.bad=0; }
        else { this.invalidate(); this.bad++; }
      };
      return true;
    }
    async disconnect() {
      this.invalidate();
      const prev=this.hid;
      this.hid=null;
      if(prev) {prev.oninputreport=null;if(prev.opened) await prev.close().catch(()=>{});}
    }
    read(source,now) {
      if(source==='hid') return this.hid?.opened && now-this.lastAt<=150?this.latest:null;
      const gp=this.pads().find(g=>'gp'+g.index===source);
      if(!gp || this.source===source && this.bound && this.bound!==gp.id) return null;
      return gamepad(gp);
    }
    clearKeys() {this.keyFlags.clear();this.keyRC.fill(0);}
    keyStep(dt) {
      const k=this.keyFlags, rc=this.keyRC, sign=(a,b)=>Number(k.has(a))-Number(k.has(b));
      const rate=k.has('ShiftLeft')||k.has('ShiftRight')?1:k.has('KeyX')?.135:.32;
      const alpha=1-Math.exp(-dt/.037);
      const want=[sign('ArrowRight','ArrowLeft'),sign('ArrowUp','ArrowDown'),sign('KeyD','KeyA')];
      for(let i=0;i<3;i++) {
        rc[i]+=alpha*(rate*want[i]-rc[i]);if(Math.abs(rc[i])<.0001) rc[i]=0;
      }
      rc[3]=clamp(rc[3]+sign('KeyW','KeyS')*dt*(k.has('KeyX')?.06:.32),0,1);
      return rc;
    }
    sample(now) {
      if(this.source==='keys') return {rc:this.keyRC,arm:null};
      return decode(this.map,this.read(this.source,now));
    }
  }
  Object.assign(L,{classic,gamepad,newMap,checked,decode,Calibration,Interlock,Radio});
})();
