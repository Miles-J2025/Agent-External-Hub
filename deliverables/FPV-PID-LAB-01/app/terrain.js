// SPDX-License-Identifier: GPL-3.0-or-later
// Original procedural training field. All dimensions are in metres.
// Static coloured triangles share a single mesh. Shadows are baked onto z=0.
(() => {
  'use strict';
  const L=globalThis.Lab;
  const rgb=c=>typeof c==='string'?[0,2,4].map(i=>parseInt(c.slice(i,i+2),16)/255):c;
  const shade=(c,f)=>rgb(c).map(x=>Math.min(1,x*f));
  const mix=(a,b,t)=>rgb(a).map((x,i)=>x*(1-t)+rgb(b)[i]*t);
  function terrain() {
    let seed=8834;
    function rand(){ seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296; }
    const data=[];
    const point=(v,c,k=0)=>data.push(...v,...c,k);
    function tri(a,b,c,col,k=0) {
      const f=rgb(col);point(a,f,k);point(b,f,k);point(c,f,k);
    }
    function quad(a,b,c,d,col,k=0) {tri(a,b,c,col,k);tri(a,c,d,col,k);}
    const shadow=v=>[v[0]+v[2]*.48,v[1]-v[2]*.68,.002];
    function rect(x,y,z,w,d,h,col,ang=0,cast=false) {
      const c=Math.cos(ang),s=Math.sin(ang);
      const corners=[[-1,-1],[1,-1],[1,1],[-1,1]].map(([a,b])=>[
        x+(c*a*w-s*b*d)/2, y+(s*a*w+c*b*d)/2,z-h/2]);
      const top=corners.map(([a,b])=>[a,b,z+h/2]);
      quad(...top,shade(col,1.08));
      quad(...corners,shade(col,.57));
      for(let i=0;i<4;i++) {
        const j=(i+1)%4;
        const sun=-.48*Math.sin(ang+i*Math.PI/2)-.68*Math.cos(ang+i*Math.PI/2);
        quad(corners[i],corners[j],top[j],top[i],shade(col,.8+sun*.26));
        if(cast) quad(shadow(corners[i]),shadow(corners[j]),shadow(top[j]),shadow(top[i]),'ffffff',2);
      }
      if(cast) quad(...top.map(shadow),'ffffff',2);
    }
    function disc(x,y,z,r,col,n=8) {
      for(let i=0;i<n;i++) {
        const a=i*Math.PI*2/n,b=(i+1)*Math.PI*2/n;
        tri([x,y,z],[x+r*Math.cos(a),y+r*Math.sin(a),z],[x+r*Math.cos(b),y+r*Math.sin(b),z],col);
      }
    }
    function cone(x,y,z,r,h,col,n=7) {
      for(let i=0;i<n;i++){
        const a=i*Math.PI*2/n,b=(i+1)*Math.PI*2/n;
        tri([x+r*Math.cos(a),y+r*Math.sin(a),z],[x+r*Math.cos(b),y+r*Math.sin(b),z],
          [x,y,z+h],shade(col,.88+.16*Math.sin(a)-.1*Math.cos(a)));
      }
    }
    const white='f8f5df',ink='23313b',red='ff5221',lemon='ffbd31';
    quad([-850,-850,0],[850,-850,0],[850,850,0],[-850,850,0],'ffffff',1);
    // Three layers of distant, faceted ridges.
    for(let band=0;band<3;band++) {
      const n=240;
      const heights=Array.from({length:n},(_,i)=>{
        const a=2*Math.PI*i/n;
        return (1+.17*Math.sin(a*7)+.18*Math.cos(a*11+band)+.13*Math.sin(a*17-2*band)+
          .07*Math.sin(a*47)+.095*(rand()-.5))*[164,86,36][band];
      });
      const rows=[];
      for(let j=0;j<7;j++) {
        const row=[];
        for(let i=0;i<n;i++) {
          const a=2*Math.PI*i/n, offset=Math.sin(a*9+band)*13;
          const radius=[600,435,320][band]-(6-j)*[27,20,11][band]+offset+rand()*16;
          row.push([radius*Math.cos(a),radius*Math.sin(a),j?heights[i]*j/6+rand()*3:-3]);
        }
        rows.push(row);
      }
      for(let j=1;j<rows.length;j++) for(let i=0;i<n;i++) {
        const i1=(i+1)%n;
        const a=rows[j-1][i],b=rows[j-1][i1],c=rows[j][i1],d=rows[j][i];
        const high=band===0?Math.min(1,Math.max(0,(c[2]+d[2]+a[2]-385)/72)):0;
        const rock=mix(['627284','566b77','476466'][band],'edf5ff',high);
        const amount=.98+.18*Math.sin(i*.36)+.18*(rand()-.5);
        tri(a,b,c,shade(rock,amount),3);tri(a,c,d,shade(rock,amount+.13*rand()-.06),3);
      }
    }
    // The tree line is behind the flying boundary.
    for(let i=0;i<960;i++) {
      const a=2*Math.PI*rand(),radius=1+rand()*.28;
      const x=Math.cos(a)*209*radius,y=Math.sin(a)*163*radius;
      const h=4+rand()*17;
      cone(x,y,0,h*.25,h,shade('2f534c',.74+rand()*.48),5);
    }
    for(let i=0;i<120;i++) {
      const a=rand()*Math.PI*2, h=4+rand()*10;
      const x=Math.cos(a)*170,y=Math.sin(a)*120;
      if(Math.abs(x)<142 && Math.abs(y)<86) continue;
      rect(x,y,h*.25,.25,.25,h*.5,'584d40');
      cone(x,y,h*.14,h*.23,h*.55,'355d4b');
      cone(x,y,h*.36,h*.18,h*.64,'416f51');
    }
    // Buildings, ribs, offset panels and an apron with roll-up doors.
    for(const [x,y,h,w,d] of L.world.buildings) {
      rect(x,y,h/2,w,d,h,'8b9ca1',0,true);
      rect(x,y,h-.26,w+.1,d+.1,.52,ink);
      const side=y>0?-1:1, edge=y+side*d/2;
      for(let i=0;i<3;i++) {
        const dx=x+(i-1)*w*.29;
        rect(dx,edge,h*.3,w*.25,.16,h*.6,'36414b');
        rect(dx,edge+side*.1,h*.55,w*.235,.08,.21,'9fbfc6');
        for(let j=1;j<6;j++) rect(dx,edge+side*.12,h*.085*j,w*.24,.04,.04,'687884');
      }
      rect(x,edge,h*.74,w+.05,.26,.24,red);
      for(let j=-6;j<=6;j++) rect(x+j*w/13,y,h+.04,.045,d,.09,'dae1db');
    }
    for(const [x,y,h] of L.world.blocks) {
      for(let k=0;k<h/2.4;k++) {
        const z=1.2+2.4*k,col=k||x===30||x===75?'cc6333':'3e7781';
        rect(x,y,z,5.8,2.4,2.4,col,0,true);
        for(let side of [-1,1]) {
          for(let j=-9;j<=9;j++) rect(x+j*.291,y+side*1.205,z,.082,.045,2.18,shade(col,.8));
          for(let j of [-1,1]) rect(x+side*2.912,y+.53*j,z,.046,.042,2.23,'d7cdad');
        }
        rect(x,y,z+1.16,5.84,2.42,.08,shade(col,.71));
      }
    }
    // Orange and white check gates, numbered on both sides. Numerals are
    // seven-segment mesh geometry, legible without a texture or web font.
    const digits=['abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg'];
    for(const [index,g] of L.world.beams.entries()) {
      const local=(u,v,z)=>[g.x+u*g.c-v*g.s,g.y+u*g.s+v*g.c,z];
      const beam=(u,v,z,w,d,h,c,sh=false)=>rect(...local(u,v,z),w,d,h,c,g.ang,sh);
      const high=index===0?lemon:red;
      for(const side of [-1,1]) {
        const y=side*(g.w/2+.1175);
        beam(0,y,g.h/2,.34,.235,g.h,high,true);
        beam(0,y,.18,.44,.39,.36,ink);
        for(let j=0;j<5;j++) beam(0,y,.6+j*(g.h-.86)/5,.353,.253,.25,white);
        for(const u of [-.18,.18]) {
          beam(u,y,g.h*.65,.027,.277,.98,ink);
          for(let j=-1;j<=1;j++) {
            const z=g.h*.65+.26*j;
            const a=u*1.11;
            tri(local(a,y-.1,z-.09),local(a,y+.10,z-.09),local(a,y,z+.067),high);
          }
        }
      }
      beam(0,0,g.h+.125,.37,g.w+.47,.25,ink,true);
      for(let j=-10;j<=10;j++) {
        beam(0,j*g.w/21,g.h+.125,.39,g.w/21,.26,j%2?high:white);
      }
      beam(0,0,g.h+.34,.45,1.14,.72,ink);
      beam(0,0,g.h+.715,.47,1.19,.045,high);
      for(const side of [-1,1]) for(let p=0;p<2;p++) {
        const str=String(index+1).padStart(2,'0');
        const cx=side*(p===0?-.19:.19);
        for(const [k,y,z,v] of [['a',0,.225,0],['b',.12,.11,1],['c',.12,-.11,1],
          ['d',0,-.225,0],['e',-.12,-.11,1],['f',-.12,.11,1],['g',0,0,0]]) {
          if(digits[+str[p]].includes(k)) beam(side*.23,cx+side*y,g.h+.34+z,.017,v?.049:.264,v?.224:.05,white);
        }
      }
      for(let j=-4;j<0;j++) {
        const x=j*1.4;
        for(const sign of [-1,1]) quad(local(x,0,.012),local(x-.61,sign*.65,.012),
          local(x-.86,sign*.65,.012),local(x-.25,0,.012),j%2?white:lemon);
      }
      for(const sign of [-1,1]) {
        const y=sign*(g.w*.5+.65);
        const [x1,y1]=local(-1.15,y,0);
        disc(x1,y1,.011,.21,ink);
        cone(x1,y1,0,.17,.48,red);cone(x1,y1,.21,.099,.23,white);
        cone(x1,y1,.31,.062,.17,red);
      }
    }
    // Field markers outside the straight flight lane.
    for(let i=0;i<17;i++) {
      for(const side of [-1,1]) {
        const x=2+5*i,y=side*5.4;
        rect(x,y,.072,.31,.24,.144,ink);
        rect(x,y,.155,.28,.19,.036,i%2?lemon:white);
      }
    }
    for(const side of [-1,1]) for(let i=0;i<6;i++) {
      const x=7+i*15,y=side*8.5,z=4.5+.35*(i%3);
      rect(x,y,z/2,.05,.05,z,ink,0,true);
      const hue=i%2?'ff7136':'18737e';
      const v=(j,k)=>[x+.28*j+.035*j*Math.sin(k*.53),y+.038*j*Math.sin(k*.7),z-k*.29];
      for(let k=0;k<12;k++)
        quad(v(0,k),v(2,k),v(2,k+1),v(0,k+1),[1,3,10].includes(k)?white:hue);
    }
    // Distant wind farm and masts.
    for(const [x,y,h] of [[244,44,44],[256,77,50],[238,108,37],[-228,-72,42],[-204,124,40],[170,-165,36]]) {
      cone(x,y,0,1.9,h*1.19,'e2e8e6',10);
      rect(x,y,h,3.3,2.5,2.6,'e5e7df');
      for(let i=0;i<3;i++){
        const a=i*Math.PI*2/3+.72+x*.035;
        const v=(s,t)=>[x-2,y+Math.cos(a)*s+Math.sin(a)*t,h+Math.sin(a)*s-Math.cos(a)*t];
        quad(v(0,-.22),v(4,-1.2),v(h*.46,-.17),v(h*.46,.18),'eeeeeb');
        tri(v(0,-.22),v(0,.64),v(h*.46,.18),'d9e4e3');
      }
    }
    return new Float32Array(data);
  }
  L.terrain=terrain;
})();
