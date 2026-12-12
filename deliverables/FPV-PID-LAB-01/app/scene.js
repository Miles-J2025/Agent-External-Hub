// SPDX-License-Identifier: GPL-3.0-or-later
(() => {
  'use strict';
  const L=globalThis.Lab;
  const uniforms=`
    uniform vec3 eye,forward,rightV,upV;
    uniform vec2 cone;
    uniform sampler2D grain;
  `;
  const skyVert=`#version 300 es
    precision highp float;
    out vec2 v;
    void main(){
      v=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);
      gl_Position=vec4(v,1.,1.);
    }`;
  const skyFrag=`#version 300 es
    precision highp float;
    in vec2 v;
    out vec4 outColor;
    ${uniforms}
    void main() {
      vec3 ray=normalize(forward+v.x*rightV*cone.x+v.y*upV*cone.y);
      float y=max(.0,ray.z);
      vec3 sun=normalize(vec3(-.48,.68,1.));
      float facing=max(0.,dot(ray,sun));
      vec3 col=mix(vec3(.87,.91,.90),vec3(.21,.54,.82),smoothstep(-.07,.86,pow(y,.67)));
      vec2 p=(eye.xy+ray.xy*130./max(.017,y))*.00009;
      p.y*=1.65;
      vec3 layer=texture(grain,p).rgb;
      float cloud=layer.x*.49+texture(grain,p*2.21).y*.27+
                  texture(grain,p*4.41).x*.14+texture(grain,p*10.41).z*.1;
      float amount=smoothstep(.52,.67,cloud)*smoothstep(.02,.28,y);
      col=mix(col,mix(vec3(.76,.84,.90),vec3(.999,.994,.959),smoothstep(.47,.72,cloud)),amount*.89);
      col+=vec3(1.,.88,.61)*(.28*pow(facing,11.)+.42*pow(facing,175.)+smoothstep(.99955,.99989,facing));
      outColor=vec4(col,1.);
    }`;
  const objectVert=`#version 300 es
    precision highp float;
    layout(location=0) in vec3 pos;
    layout(location=1) in vec3 color;
    layout(location=2) in float tag;
    ${uniforms}
    out vec3 point,tint;
    flat out float kind;
    void main() {
      vec3 d=pos-eye;
      float z=dot(forward,d);
      // Horizontal FOV, near .025 m, far 1300 m.
      gl_Position=vec4(dot(rightV,d)/cone.x,dot(upV,d)/cone.y,z*1.00003846-.05000096,z);
      point=pos;tint=color;kind=tag;
    }`;
  const objectFrag=`#version 300 es
    precision highp float;
    ${uniforms}
    in vec3 point,tint;
    flat in float kind;
    out vec4 outColor;
    float edge(float v,float width,float aa) {
      return 1.-smoothstep(width-aa,width+aa,abs(v));
    }
    float repeatLine(float d,float period,float width,float aa){
      return edge(mod(d+.5*period,period)-.5*period,width,aa)*(1.-smoothstep(.04,.72,aa/period));
    }
    void main(){
      float dist=length(point-eye);
      vec3 col=tint;
      float haze=1.-exp(-.00255*dist);
      if(kind>.5 && kind<2.5) {
        vec2 p=point.xy;
        vec2 aa=clamp(fwidth(p)*.55,vec2(.0001),vec2(8.));
        float a=texture(grain,p*.0054).r;
        float b=texture(grain,p*.054).g;
        float c=texture(grain,p*.49).b;
        float d=texture(grain,p*.00075).g;
        float mow=smoothstep(.1,.8,sin(p.x*.94));
        vec3 lawn=mix(vec3(.22,.40,.22),vec3(.65,.71,.33),.36*a+.13*b+.07*c+.44*d);
        lawn*=.88+.14*b+.17*c+.055*mow;
        float apron=edge(p.y,4.55,aa.y)*smoothstep(-10.,-9.95,p.x)*(1.-smoothstep(90.,90.1,p.x));
        vec3 tar=mix(vec3(.24,.28,.32),vec3(.37,.42,.44),a);
        tar+=.075*(b-.5)+.087*(c-.5);
        float seam=max(repeatLine(p.x+2.,5.,.018,aa.x),repeatLine(p.y,2.25,.015,aa.y));
        tar*=1.-.24*seam;
        float curb=edge(abs(p.y)-4.15,.132,aa.y);
        vec3 curbc=mix(vec3(.99,.96,.88),vec3(.99,.32,.1),step(1.,mod(p.x,2.)));
        tar=mix(tar,curbc,curb);
        float center=edge(p.y,.058,aa.y)*repeatLine(p.x,3.,.68,aa.x);
        float parallel=edge(abs(p.y)-3.8,.048,aa.y);
        tar=mix(tar,vec3(.91,.90,.77),.80*max(center,parallel));
        float marker=repeatLine(p.x,5.,.057,aa.x)*edge(abs(p.y)-3.4,.34,aa.y);
        tar=mix(tar,vec3(.97,.73,.19),marker);
        float grid=max(repeatLine(p.x,5.,.023,aa.x),repeatLine(p.y,5.,.023,aa.y));
        lawn=mix(lawn,vec3(.90,.93,.76),grid*.39*(1.-smoothstep(18.,60.,dist)));
        col=mix(lawn,tar,apron);
        if(kind>1.5)col*=vec3(.54,.64,.74);
      }
      if(kind>2.5) haze=1.-exp(-.0018*dist);
      vec3 mist=vec3(.77,.855,.90);
      col=mix(col,mist,clamp(haze,0.,.94));
      outColor=vec4(col,1.);
    }`;
  function program(gl,v,f) {
    function compile(type,code) {
      const shader=gl.createShader(type);
      gl.shaderSource(shader,code);gl.compileShader(shader);
      if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(shader));
      return shader;
    }
    const prog=gl.createProgram();
    gl.attachShader(prog,compile(gl.VERTEX_SHADER,v));gl.attachShader(prog,compile(gl.FRAGMENT_SHADER,f));
    gl.linkProgram(prog);
    if(!gl.getProgramParameter(prog,gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(prog));
    const fields={};
    for(const k of ['eye','forward','upV','rightV','cone']) fields[k]=gl.getUniformLocation(prog,k);
    return {prog,fields};
  }
  class Scene {
    constructor(canvas) {
      this.canvas=canvas;
      this.gl=canvas.getContext('webgl2',{alpha:false,antialias:true,depth:true,desynchronized:true});
      if(!this.gl) {this.ctx=canvas.getContext('2d',{alpha:false});return;}
      this.setup();
      canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();this.lost=true;});
      canvas.addEventListener('webglcontextrestored',()=>{this.setup();this.lost=false;});
    }
    setup() {
      const gl=this.gl;
      this.sky=program(gl,skyVert,skyFrag);
      this.solid=program(gl,objectVert,objectFrag);
      const buf=gl.createBuffer(), data=L.terrain();
      this.vao=gl.createVertexArray();gl.bindVertexArray(this.vao);
      gl.bindBuffer(gl.ARRAY_BUFFER,buf); gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);
      for(let i=0;i<3;i++){
        gl.enableVertexAttribArray(i);
        gl.vertexAttribPointer(i,i===2?1:3,gl.FLOAT,false,28,i*12);
      }
      this.count=data.length/7;
      const tex=gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D,tex);
      const grain=new Uint8Array(256*256*4);
      for(let i=0,s=5492;i<grain.length;i++) {s=(Math.imul(s,1664525)+1013904223)>>>0;grain[i]=s>>>24;}
      gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,256,256,0,gl.RGBA,gl.UNSIGNED_BYTE,grain);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
    }
    draw(p,q,tilt,fov,split=null) {
      const W=this.canvas.width,H=this.canvas.height;
      const main=L.camera(p,q,tilt);
      this.last=main;
      if(this.lost || !W || !H) return;
      const gl=this.gl;
      if(!gl) return this.flat(main,fov,split);
      gl.clearDepth(1);gl.depthMask(true);gl.clear(gl.DEPTH_BUFFER_BIT);
      const drawOne=(camera,x,width)=>{
        gl.viewport(x,0,width,H);
        const focal=Math.tan(fov*L.RAD/2);
        const setup=({prog,fields:f})=>{
          gl.useProgram(prog);gl.uniform3fv(f.eye,camera.eye);
          gl.uniform3fv(f.forward,camera.forward);gl.uniform3fv(f.rightV,camera.right);
          gl.uniform3fv(f.upV,camera.up);gl.uniform2f(f.cone,focal,focal*H/width);
        };
        gl.disable(gl.DEPTH_TEST);gl.bindVertexArray(null);
        setup(this.sky);gl.drawArrays(gl.TRIANGLES,0,3);
        gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LESS);gl.bindVertexArray(this.vao);
        setup(this.solid);gl.drawArrays(gl.TRIANGLES,0,this.count);
      };
      if(split) {
        const w=W>>1;
        drawOne(main,0,w);drawOne(split,w,W-w);
      } else drawOne(main,0,W);
    }
    // Canvas2D fallback keeps a correct pinhole projection and near clipping
    // even if a browser disables WebGL2. It omits distant scenery and texture.
    flat(main,fov,split) {
      const ctx=this.ctx,H=this.canvas.height,W=this.canvas.width;
      const views=split?[main,split]:[main];
      views.forEach((cam,k)=>{
        const w=W/views.length, focal=w/(2*Math.tan(fov*L.RAD*.5));
        ctx.save();ctx.translate(w*k,0);ctx.beginPath();ctx.rect(0,0,w,H);ctx.clip();
        const dot=(v,a)=>v[0]*a[0]+v[1]*a[1]+v[2]*a[2];
        const view=v=>{
          const u=v.map((x,i)=>x-cam.eye[i]);
          return [dot(u,cam.right),dot(u,cam.up),dot(u,cam.forward)];
        };
        function poly(vertices,fill,stroke) {
          const vv=vertices.map(view), pts=[];
          for(let i=0;i<vv.length;i++) {
            const a=vv[i],b=vv[(i+1)%vv.length];
            if(a[2]>.03) pts.push(a);
            if((a[2]>.03)!==(b[2]>.03)) pts.push(a.map((u,j)=>u+(b[j]-u)*(.03-a[2])/(b[2]-a[2])));
          }
          if(!pts.length) return;
          ctx.beginPath();
          for(const [u,v,z] of pts) ctx.lineTo(w/2+focal*u/z,H/2-focal*v/z);
          if(fill) {ctx.closePath();ctx.fillStyle=fill;ctx.fill();}
          if(stroke) {ctx.strokeStyle=stroke;ctx.stroke();}
        }
        ctx.fillStyle='#85bddb';ctx.fillRect(0,0,w,H);
        poly([[-900,-900,0],[900,-900,0],[900,900,0],[-900,900,0]],'#738c50');
        poly([[-10,-4.55,0],[90,-4.55,0],[90,4.55,0],[-10,4.55,0]],'#515e64');
        for(let x=-200;x<=200;x+=5){
          poly([[x,-170,0],[x,170,0]],null,'#ffffff47');
          poly([[-200,x,0],[200,x,0]],null,'#ffffff47');
        }
        const faces=[];
        for(const b of L.world.solids) {
          const corner=(j,t)=>{
            const x=j===0||j===3?-b.w/2:b.w/2, y=j<2?-b.d/2:b.d/2;
            return [b.x+b.c*x-b.s*y,b.y+b.s*x+b.c*y,b.z+t*b.h/2];
          };
          for(let i=0;i<6;i++){
            const j=(i+1)%4;
            const vs=i<4?[corner(i,-1),corner(j,-1),corner(j,1),corner(i,1)]:
              [0,1,2,3].map(n=>corner(n,i===4?1:-1));
            faces.push([vs.reduce((sum,a)=>sum+view(a)[2],0),vs,
              ['post','bar'].includes(b.type)?'#fb612a':b.type==='container'?'#328391':'#788894']);
          }
        }
        faces.sort((a,b)=>b[0]-a[0]);
        for(const [,vs,col] of faces) poly(vs,col,'#e6e7e5');
        ctx.restore();
      });
    }
  }
  L.Scene=Scene;
})();
