// SPDX-License-Identifier: GPL-3.0-or-later
// World and body are right-handed, x forward, y left, z up. Quaternions
// [w,x,y,z] map body vectors to the world. Displayed yaw is right-positive.
(() => {
  'use strict';
  const L=globalThis.Lab, {DT,HZ,DIV,DEG,RAD,model:m,clamp,world}=L;
  const ARM=m.wheelbase/Math.sqrt(8), RPMRAD=m.maxRpm*Math.PI/30;
  const gainUp=1-Math.exp(-DT/m.motorUp), gainDown=1-Math.exp(-DT/m.motorDown);
  const sagGain=1-Math.exp(-DT/.028);
  // Rotor reaction signs in BF QUADX order: rear right, front right, rear left, front left.
  const reaction=[1,-1,-1,1];
  const init = (kind='ground',seed=10517) => ({
    kind, seed, model:m.id, noise:1, resonance:0,
    z:kind==='ground'?m.floor:kind==='course'?1.65:18,
    speed:kind==='course'?5:0
  });
  function initial(o) {
    if(!o || !['ground','air','course'].includes(o.kind) || o.model!==m.id ||
      !Number.isInteger(o.seed) || o.seed<1 || o.seed>4294967295 ||
      ![o.noise,o.resonance,o.z,o.speed].every(Number.isFinite) ||
      o.noise<0 || o.noise>8 || o.resonance<0 || o.resonance>8 ||
      o.z<m.floor || o.z>150 || Math.abs(o.speed)>40) throw Error('初态无效或机型不匹配');
    return {kind:o.kind,model:m.id,seed:o.seed,noise:o.noise,resonance:o.resonance,z:o.z,speed:o.speed};
  }
  function axes(q) {
    const [a,b,c,d]=q;
    return [
      [1-2*(c*c+d*d), 2*(b*c+a*d), 2*(b*d-a*c)],
      [2*(b*c-a*d), 1-2*(b*b+d*d), 2*(c*d+a*b)],
      [2*(b*d+a*c), 2*(c*d-a*b), 1-2*(b*b+c*c)]
    ];
  }
  function euler(q) {
    const [x,y,z]=axes(q);
    return [Math.atan2(y[2],z[2])*DEG, -Math.asin(clamp(x[2],-1,1))*DEG,
      -Math.atan2(x[1],x[0])*DEG];
  }
  // This is the only camera transform. There is no stabilizer, shake
  // animation, third-person lag or access to controller gains.
  function camera(p,q,angle) {
    const [f,l,u]=axes(q), s=Math.sin(angle*RAD), c=Math.cos(angle*RAD);
    return {
      eye:p.map((x,i)=>x+.061*f[i]+.027*u[i]),
      right:l.map(x=>-x), forward:f.map((v,i)=>c*v+s*u[i]), up:u.map((v,i)=>c*v-s*f[i])
    };
  }
  const columns=['t_s','x_m','y_m','z_m','vx','vy','vz','qw','qx','qy','qz',
    'roll_dps','pitch_dps','yaw_dps','rc_roll','rc_pitch','rc_yaw','throttle',
    'sp_r','sp_p','sp_y','gyro_r','gyro_p','gyro_y','error_r','error_p','error_y',
    'P_r','P_p','P_y','I_r','I_p','I_y','D_r','D_p','D_y','FF_r','FF_p','FF_y',
    'duty1','duty2','duty3','duty4','rpm1','rpm2','rpm3','rpm4','sat','mix_range','tpa',
    'volts','amps','gate','raw_r','raw_p','raw_y','torque_r_Nm','torque_p_Nm','torque_y_Nm',
    'sum_r','sum_p','sum_y','sensor_clip'];
  const C=columns.length, BLOCK=1024;
  // Keep bounded blocks even for long free flight. 4 kHz lab, 1 kHz field.
  class Trace {
    constructor(rate=1000,seconds=125) {
      this.rate=rate;
      this.stride=HZ/rate;
      this.blocks=[];
      this.limit=Math.ceil(rate*seconds/BLOCK);
      this.length=0;
      this.first=0;
    }
    slot(i,create=false) {
      const k=(i>>>10)%this.limit;
      if(!this.blocks[k] && create) this.blocks[k]=new Float32Array(C*BLOCK);
      return this.blocks[k];
    }
    value(i,col) { return this.slot(i)[(i% BLOCK)*C+col]; }
    row(i) {
      if(this.length===0) return null;
      i=clamp(Math.round(i),this.first,this.length-1);
      const a=(i% BLOCK)*C;
      return this.slot(i).subarray(a,a+C);
    }
    at(t) { return this.row(t*this.rate); }
    push(s,rc) {
      const n=this.length++, b=this.slot(n,true), j=(n%BLOCK)*C;
      this.first=Math.max(0,this.length-this.limit*BLOCK);
      const y=s.fc.output, v=s.vel, w=s.omega;
      b[j]=s.tick*DT;
      b.set(s.pos,j+1); b.set(v,j+4); b.set(s.q,j+7);
      for(let a=0;a<3;a++) {
        const sign=a===2?-1:1;
        b[j+11+a]=w[a]*DEG*sign;
        b[j+18+a]=y[4+a]*sign;
        b[j+21+a]=y[7+a]*sign;
        b[j+24+a]=(y[4+a]-y[7+a])*sign;
        b[j+27+a]=y[10+a]*sign;
        b[j+30+a]=y[13+a]*sign;
        b[j+33+a]=y[16+a]*sign;
        b[j+36+a]=y[19+a]*sign;
        b[j+53+a]=y[28+a]*sign;
        b[j+56+a]=rc[4+a];
        b[j+59+a]=y[22+a]*sign;
      }
      for(let i=0;i<4;i++) {
        b[j+14+i]=rc[i]; b[j+39+i]=y[i]; b[j+43+i]=s.n[i]*m.maxRpm;
      }
      b[j+47]=s.sat?1:0; b[j+48]=y[25]; b[j+49]=y[26];
      b[j+50]=s.voltage; b[j+51]=s.current; b[j+52]=s.gate;
      b[j+62]=s.clipped?1:0;
    }
  }

  class Craft {
    constructor(config=L.defaults(),state=init(),trace=null) {
      this.initial=initial(state);
      this.fc=new L.Controller(config,state.kind==='ground'?0:L.hover());
      this.trace=trace;
      this.seed=state.seed>>>0; this.tick=0;
      this.pos=[0,0,state.z]; this.vel=[state.speed,0,0];
      this.omega=[0,0,0]; this.q=[1,0,0,0];
      this.n=Array(4).fill(state.kind==='ground'?0:Math.sqrt(m.mass*m.gravity/(4*m.thrustN)));
      this.phase=[0,2.1,4.4,5.5]; this.mode=[0,0,0]; this.modeD=[0,0,0];
      this.current=1.1+4*m.currentFull*this.n[0]**3;
      this.voltage=m.volts-m.resistance*this.current; this.gate=0;
      this.sat=false; this.clipped=false; this.stop=''; this.touch=state.kind==='ground';
      this.airborne=!this.touch;
    }
    get time() {return this.tick*DT;}
    noise() {
      let z=this.seed; z^=z<<13; z^=z>>>17; z^=z<<5;
      this.seed=z>>>0;
      return (this.seed/4294967296-.5)*3.464101615;
    }
    sense(rc) {
      const u=this.fc.input, w=this.omega, n=this.n;
      let lineR=0,lineP=0,lineY=0;
      for(let i=0;i<4;i++) {
        u[i+7]=n[i]*m.maxRpm/60;
        const a=this.phase[i]=(this.phase[i]+n[i]*RPMRAD*DT)%(2*Math.PI);
        const amp=n[i]*n[i]*(1+i*.14);
        lineR+=amp*Math.sin(a);
        lineP+=amp*Math.cos(a);
        lineY+=reaction[i]*amp*Math.sin(a)*.55;
      }
      this.clipped=false;
      for(let i=0;i<3;i++) {
        // A lightly damped 195 Hz sensor mount, driven by rotating
        // imbalance only. It does not rotate or translate the camera.
        const drive=i===0?lineR:i===1?lineP:lineY;
        const h=DT*2*Math.PI*195;
        this.modeD[i]+=h*(drive-this.mode[i]-.14*this.modeD[i]);
        this.mode[i]+=h*this.modeD[i];
        const disturbance=this.initial.noise*(.28*this.noise()+1.5*drive)+
          this.initial.resonance*this.mode[i];
        u[i]=w[i]*DEG+disturbance;
        if(Math.abs(u[i])>1998) this.clipped=true;
      }
      u[3]=rc[0]; u[4]=rc[1]; u[5]=-rc[2]; u[6]=rc[3]; u[11]=this.voltage/m.cells;
      this.fc.e.lab_step();
      const y=this.fc.output;
      this.sat=y[25]>=1 || Math.max(y[0],y[1],y[2],y[3])>=.9999 ||
        Math.max(Math.abs(y[22]),Math.abs(y[23]),Math.abs(y[24]))>=500;
    }
    step(rc) {
      if(this.stop) return;
      this.sense(rc);
      if(this.trace && this.tick%this.trace.stride===0) this.trace.push(this,rc);
      this.advance(this.fc.output,rc);
    }
    advance(duty,rc) {
      const n=this.n, w=this.omega, q=this.q, v=this.vel, p=this.pos;
      let lift=0, current=1.1, roll=0,pitch=0,yaw=0,spin=0;
      const k=m.loadCurve, volts=this.voltage/m.volts;
      for(let i=0;i<4;i++) {
        const demand=duty[i]*volts;
        // Quasi-static motor torque vs quadratic load; finite spin-up and
        // active braking. Electrical and aerodynamic parameters are assumed.
        const target=(Math.sqrt(1+4*k*(1+k)*demand)-1)/(2*k);
        const dn=(target-n[i])*(target>n[i]?gainUp:gainDown);
        const rpm=n[i]+=dn;
        const force=m.thrustN*rpm*rpm;
        current+=m.currentFull*rpm*rpm*rpm;
        lift+=force;
        roll+=(i<2?-1:1)*ARM*force;
        pitch+=(i%2===0?1:-1)*ARM*force;
        yaw+=reaction[i]*(m.yawArm*force+m.rotorJ*RPMRAD*dn*HZ);
        spin-=reaction[i]*m.rotorJ*RPMRAD*rpm;
      }
      this.current=current;
      this.voltage+=(m.volts-m.resistance*current-this.voltage)*sagGain;
      const [a,b,c,d]=q, [wx,wy,wz]=w, I=m.inertia;
      const damp=m.damping;
      // Euler's equation in body coordinates, with rotor angular momentum.
      const dx=(roll+rc[4]+(I[1]-I[2])*wy*wz-wy*spin-(damp[0]+m.angularDrag*Math.abs(wx))*wx)/I[0];
      const dy=(pitch+rc[5]+(I[2]-I[0])*wx*wz+wx*spin-(damp[1]+m.angularDrag*Math.abs(wy))*wy)/I[1];
      const dz=(yaw-rc[6]+(I[0]-I[1])*wx*wy-(damp[2]+m.angularDrag*Math.abs(wz))*wz)/I[2];
      const x=w[0]=wx+DT*dx, y=w[1]=wy+DT*dy, z=w[2]=wz+DT*dz;
      // Normalized midpoint-rate quaternion integration.
      const l=(wx+x)*DT/4, j=(wy+y)*DT/4, h=(wz+z)*DT/4;
      q[0]=a-b*l-c*j-d*h; q[1]=b+a*l+c*h-d*j;
      q[2]=c+a*j+d*l-b*h; q[3]=d+a*h+b*j-c*l;
      const inv=1/Math.sqrt(q[0]**2+q[1]**2+q[2]**2+q[3]**2);
      q[0]*=inv;q[1]*=inv;q[2]*=inv;q[3]*=inv;
      const ux=2*(b*d+a*c), uy=2*(c*d-a*b), uz=1-2*(b*b+c*c);
      // Resolve axial/planar drag in the body frame and rotate it back.
      const fx=1-2*(c*c+d*d), fy=2*(b*c+a*d), fz=2*(b*d-a*c);
      const lx=2*(b*c-a*d), ly=1-2*(b*b+d*d), lz=2*(c*d+a*b);
      const vf=fx*v[0]+fy*v[1]+fz*v[2], vl=lx*v[0]+ly*v[1]+lz*v[2], vu=ux*v[0]+uy*v[1]+uz*v[2];
      const Ff=-(m.linearDrag+m.drag[0]*Math.abs(vf))*vf;
      const Fl=-(m.linearDrag+m.drag[1]*Math.abs(vl))*vl;
      const Fu=lift-(m.linearDrag+m.drag[2]*Math.abs(vu))*vu;
      v[0]+=DT*(Ff*fx+Fl*lx+Fu*ux)/m.mass;
      v[1]+=DT*(Ff*fy+Fl*ly+Fu*uy)/m.mass;
      v[2]+=DT*((Ff*fz+Fl*lz+Fu*uz)/m.mass-m.gravity);
      const px=p[0], py=p[1];
      p[0]+=DT*v[0];p[1]+=DT*v[1];p[2]+=DT*v[2]; this.tick++;
      if(!Number.isFinite(x+y+z+p[0]+p[1]+p[2]+inv) || Math.max(Math.abs(x),Math.abs(y),Math.abs(z))>100) {
        this.stop='数值保护'; return;
      }
      this.touch=p[2]<=m.floor;
      if(this.touch) {
        p[2]=m.floor;
        if(v[2]<-3 || uz<.72 || v[0]**2+v[1]**2>100) {this.stop='触地';return;}
        v[2]=Math.max(0,v[2]); v[0]*=.993; v[1]*=.993;
        w[0]*=.94; w[1]*=.94; w[2]*=.96;
      } else if(p[2]>.2) this.airborne=true;
      if(p[2]<8.3 && world.contact(p[0],p[1],p[2])) this.stop='撞击障碍';
      if(Math.abs(p[0])>200 || Math.abs(p[1])>155 || p[2]>170) this.stop='飞出场地';
      if(world.gateAt(p[0],p[1],p[2],this.gate,px,py)) this.gate++;
    }
  }
  Object.assign(L,{init,initial,axes,euler,camera,columns,Trace,Craft});
})();
