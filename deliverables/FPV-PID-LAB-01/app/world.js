// SPDX-License-Identifier: GPL-3.0-or-later
// Eastbound straight and a returning slalom. The scene consumes exactly
// the same gate solids as the collision detector (metres, x forward, y left).
(() => {
  'use strict';
  const L=globalThis.Lab;
  const gates = [[13,0,3.65,5],[32,0,3.65,5],[54,0,4.25,5.5],[80,0,4.8,6],
    [105,-8,5,6],[113,-27,5,6],[95,-40,4.5,6],[68,-36,4,5.5],[42,-44,4,5.5],
    [15,-38,5,6],[-9,-33,5,6],[-19,-14,5,6]];
  const beams=[], solids=[];
  const box=(x,y,z,w,d,h,type,ang=0) => {
    const b={x,y,z,w,d,h,type,ang,c:Math.cos(ang),s:Math.sin(ang)};
    solids.push(b); return b;
  };
  gates.forEach(([x,y,h,w],i)=>{
    const ang=([0,0,0,0,-40,-105,-165,180,180,155,145,70][i])*L.RAD;
    const c=Math.cos(ang),s=Math.sin(ang);
    const group={x,y,h,w,c,s,ang,posts:[]};
    for(const side of [-1,1]) {
      const b=(w/2+.1175)*side;
      group.posts.push(box(x-s*b,y+c*b,h/2,.34,.235,h,'post',ang));
    }
    group.posts.push(box(x,y,h+.125,.37,w+.47,.25,'bar',ang));
    beams.push(group);
  });
  const buildings=[[35,27,7,24,12],[68,30,5,19,10],[-20,34,5,16,10],[121,20,8,23,15],
    [58,-69,7,25,13],[-43,-40,6,12,17]];
  buildings.forEach(([x,y,h,w,d])=>box(x,y,h/2,w,d,h,'hangar'));
  const blocks=[[24,-13,2.4],[30,-13,2.4],[52,13,2.4],[52,16,4.8],[75,-19,2.4],
    [81,-19,2.4],[123,-48,2.4],[-18,12,2.4],[24,-57,2.4]];
  blocks.forEach(([x,y,h])=>box(x,y,h/2,5.8,2.4,h,'container'));
  function contact(x,y,z,r=L.model.radius) {
    // Closest-point sphere vs oriented boxes. Ignore remote obstacles
    // before the local transform. 4 kHz prevents normal-speed tunnelling.
    for(let i=0;i<solids.length;i++) {
      const b=solids[i], dx=x-b.x, dy=y-b.y;
      if(Math.abs(dx)>b.w+b.d+r || Math.abs(dy)>b.w+b.d+r) continue;
      const a=Math.max(0,Math.abs(dx*b.c+dy*b.s)-b.w*.5);
      const t=Math.max(0,Math.abs(-dx*b.s+dy*b.c)-b.d*.5);
      const k=Math.max(0,Math.abs(z-b.z)-b.h*.5);
      if(a*a+t*t+k*k<=r*r) return b.type;
    }
    return '';
  }
  function gateAt(x,y,z,idx,prevX,prevY) {
    const g=beams[idx];
    if(!g) return false;
    const a=x-g.x,b=y-g.y;
    return a*g.c+b*g.s>=0 && (prevX-g.x)*g.c+(prevY-g.y)*g.s<0 &&
      Math.abs(-a*g.s+b*g.c) < g.w*.5-L.model.radius && z<g.h-L.model.radius;
  }
  L.world={beams,solids,buildings,blocks,contact,gateAt};
})();
