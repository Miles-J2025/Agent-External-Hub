// SPDX-License-Identifier: GPL-3.0-or-later
(() => {
  'use strict';
  const L=globalThis.Lab, $=id=>document.getElementById(id);
  const {decimal:num,clamp,diff,get,set,labels,AXES}=L;
  const icons={
    fly:'M3 10 21 3l-7 18-3.5-7.5L3 10Zm7.5 3.5L21 3',
    flask:'M8 3h8M10 3v6l-6 10a1.4 1.4 0 0 0 1.2 2h13.6a1.4 1.4 0 0 0 1.2-2L14 9V3M8 14h8',
    radio:'M7 7h10c2 0 3 2 4 7s-1 7-4 4l-2-2H9l-2 2c-3 3-5 1-4-4s2-7 4-7ZM8 10v4m-2-2h4m6-1h.1m1.9 2h.1M9 7 6 3m9 4 3-4',
    mute:'M3 9h4l5-4v14l-5-4H3ZM16 10l5 5m0-5-5 5',
    sound:'M3 9h4l5-4v14l-5-4H3Zm13-1a6 6 0 0 1 0 8m3-11a10 10 0 0 1 0 14',
    settings:'M3 6h5m4 0h9M3 12h11m4 0h3M3 18h3m4 0h11M8 4v4h4V4H8Zm6 6v4h4v-4h-4ZM6 16v4h4v-4H6Z',
    help:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0ZM9 9a3 3 0 1 1 4.5 2.6C12 12.5 12 13 12 14m0 3v.1',
    full:'M3 9V3h6m6 0h6v6m0 6v6h-6M9 21H3v-6',
    exit:'M9 3v6H3m12-6v6h6M3 15h6v6m6 0v-6h6',
    close:'M5 5l14 14M5 19 19 5',
    save:'M4 3h13l4 4v14H4ZM8 3v6h8V3M8 21v-7h9v7',
    undo:'M9 4 3 10l6 6M3 10h11c4 0 6 2 6 6v3',
    reset:'M4 5v6h6m-6 0a8 8 0 1 1 2 7',
    export:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
    wave:'M2 12h4l3-8 5 16 3-8h5',
    panel:'M3 4h18v16H3zM15 4v16',
    power:'M12 2v10M7 5a9 9 0 1 0 10 0',
    play:'M6 3v18l14-9Z',pause:'M7 4v16m10-16v16'
  };
  const ico=name=>'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="'+
    (name==='pause'?3:1.8)+'" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="'+icons[name]+'"/></svg>';
  document.querySelectorAll('[data-icon]').forEach(e=>e.insertAdjacentHTML('afterbegin',ico(e.dataset.icon)));
  const press=(el,on)=>el.setAttribute('aria-pressed',String(on));
  const txt=(id,str)=>{if($(id).textContent!==str)$(id).textContent=str;};
  const fill=el=>el.style.setProperty('--fill',100*clamp((el.value-el.min)/(el.max-el.min),0,1)+'%');
  const file=decodeURIComponent(location.pathname.split('/').pop()||'index.html');
  txt('filename',file);document.title=file+' · 航迹 FPV 实验室';
  let toastTimer;
  function say(message,warn=false,ms=3200) {
    clearTimeout(toastTimer);txt('notice',message);
    $('notice').hidden=false;$('notice').classList.toggle('warn',warn);
    toastTimer=setTimeout(()=>$('notice').hidden=true,ms);
  }
  function load(key,fallback,valid=x=>x) {
    try {const stored=localStorage.getItem('fpv1-'+key);return stored===null?fallback:valid(JSON.parse(stored));}
    catch {return fallback;}
  }
  function save(key,value) {
    try {localStorage.setItem('fpv1-'+key,JSON.stringify(value));return true;}
    catch {say('此环境不允许本地保存。可在“数据”中导出记录。',true);return false;}
  }
  const stored=load('profile',L.defaults(),L.validate);
  const viewDefaults={tilt:15,fov:105,hud:true,sticks:true,guide:true};
  const view=load('camera',viewDefaults,o=>({
    tilt:clamp(Number(o.tilt)||0,-15,60),fov:clamp(Number(o.fov)||105,65,140),
    hud:o.hud!==false,sticks:o.sticks!==false,guide:o.guide!==false
  }));
  const S={applied:structuredClone(stored),draft:structuredClone(stored),saved:stored,history:[],
    mode:'free',axis:1,page:'pid',aside:true,diag:false,live:null,last:null,held:null,reason:'',
    a:null,b:null,playing:false,time:0,duration:0,busy:false,token:0,view,
    settings:{seed:10517,noise:1,resonance:0,amount:1},dirty:true,
    radio:new L.Radio(),lock:new L.Interlock(),audio:new L.MotorSound(),generation:0,
    statsA:null,statsB:null,immersive:false,latency:[],frames:[]};
  const scene=new L.Scene($('scene'));
  const plot=new L.Plot($('plot'),$('legend'));
  const initialRow=new Float32Array(L.columns.length);
  initialRow[3]=1.65;initialRow[7]=1;initialRow[50]=L.model.volts;
  const groups={pid:['p','i','d','ff','dMin'],rates:['center','max','expo'],filter:Object.keys(L.extra)};
  const descriptions={p:'比例',i:'积分',d:'微分',ff:'前馈',dMin:'动态 D 下限'};
  const tips={pid:'D min 为 0 或不低于 D 时，使用固定 D。',
    rates:'Actual rates · 中心灵敏度与满杆角速度步长为 10°/s。',
    filter:'截止频率为 0 时关闭该级。滤波频率、RPM 与陷波数量在下次解锁或重飞生效。'};
  let lastMark=null;
  function remember() {
    S.history.push(structuredClone(S.draft));
    if(S.history.length>40) S.history.shift();
  }
  function syncDraft() {
    const ref=S.mode==='lab'&&S.a?S.a.record.profile:S.applied;
    const changes=diff(ref,S.draft), pending=diff(S.applied,S.draft);
    txt('dirty',S.mode==='lab'?changes.length+' 项差异':pending.length?'待应用 · '+pending.length+' 项':
      diff(S.saved,S.applied).length?'已应用 · 未保存':'已应用');
    $('dirty').classList.toggle('changed',changes.length>0);
    const diffKeys=diff(S.draft,S.b?.record.profile??S.draft);
    if(S.mode==='lab' && S.b && !S.busy) {
      const stale=diffKeys.length>0;
      $('finding').classList.toggle('accent',stale);
      if(stale)txt('finding','图表仍为上次结果。按“同杆量重飞 B”更新。');
      else if(S.finding)txt('finding',S.finding);
    }
    $('undo').disabled=!S.history.length;
    $('apply').disabled=!pending.length;
    $('save').disabled=!diff(S.saved,S.draft).length;
    $('compareB').disabled=S.busy || !S.a || !!S.a.record.changes.length || changes.length!==1;
    $('clone').disabled=!changes.length || !S.a;
    $('suggest').disabled=!S.a || S.busy || !!S.a.record.changes.length;
    $('flyB').hidden=!S.b || S.busy || !!diff(S.draft,S.b.record.profile).length;
    if(S.mode==='lab') {
      const k=changes[0];
      txt('difference',S.a?.record.changes.length?'A 含热调事件，仅可原样回放':
        !changes.length?'A 与编辑值相同，改一项后重飞':
        changes.length===1?L.label(k)+'　'+get(ref,k)+' → '+get(S.draft,k):
        '请只保留一个改动 · '+changes.map(L.label).join('、'));
    }
    for(const el of $('adjustments').querySelectorAll('[data-key]')) {
      const k=el.dataset.key,v=get(S.draft,k);
      const slider=el.querySelector('[type=range]'),number=el.querySelector('input[type=number],select');
      if(number!==document.activeElement) number.value=v;
      if(slider) {slider.value=v;fill(slider);}
      el.querySelector('small').textContent=changes.includes(k)?(S.mode==='lab'?'A ':'原 ')+get(ref,k):'';
    }
  }
  function fields() {
    for(const el of $('axes').children) press(el,+el.dataset.index===S.axis);
    for(const el of $('page').children) press(el,el.dataset.page===S.page);
    const parent=$('adjustments'); parent.replaceChildren();
    for(const field of groups[S.page]) {
      const k=S.page==='filter'?field:AXES[S.axis]+'.'+field;
      const [name,min,max,step]=L.field(k);
      const div=document.createElement('div');div.className='field';div.dataset.key=k;
      const id='param-'+field;
      div.innerHTML='<div><label for="'+id+'"><strong>'+name+'</strong>'+(descriptions[field]||'')+
        '<small></small></label>'+(field!=='tpaPD'?'<input type="range" aria-label="'+L.label(k)+
        ' 滑块" min="'+min+'" max="'+max+'" step="'+step+'">':'')+'</div>'+
        (field==='tpaPD'?'<select id="'+id+'"><option value="0">D</option><option value="1">PD</option></select>':
        '<input id="'+id+'" aria-label="'+L.label(k)+'" type="number" min="'+min+'" max="'+max+'" step="'+step+'">');
      for(const el of div.querySelectorAll('input,select')) {
        const edit=()=>{
          if(el.value==='' || !el.validity.valid) return;
          const v=Number(el.value);
          if(!Number.isFinite(v)||get(S.draft,k)===v) return;
          if(lastMark!==el){remember();lastMark=el;}
          set(S.draft,k,v);syncDraft();
          if(S.mode==='lab'&&S.b && diff(S.draft,S.b.record.profile).length) {
            txt('finding','图中仍为上次重飞结果。按“同杆量重飞 B”更新。');
          }
        };
        el.addEventListener('input',edit);
        el.addEventListener('change',()=>{edit();lastMark=null;});
        el.addEventListener('blur',()=>{
          lastMark=null;
          if(!el.validity.valid || el.value==='') {el.value=get(S.draft,k); say('已恢复上一个有效值，范围 '+min+'–'+max+'，步长 '+step,true);}
        });
        el.addEventListener('keydown',e=>{if(e.key==='Enter') el.blur();});
      }
      parent.append(div);
    }
    const tip=document.createElement('p');tip.textContent=tips[S.page];parent.append(tip);
    syncDraft();
  }
  function replaceDraft(p,rememberIt=true) {
    if(rememberIt) remember();
    S.draft=structuredClone(p);fields();
  }
  function apply() {
    const p=L.validate(S.draft);
    if(S.live) {
      if(diff(S.applied,p).some(k=>L.cold.has(k))) {
        say('滤波拓扑已更改，请上锁后应用或使用同杆量重飞。',true);return false;
      }
      if(S.live.record.changes.length>=256) {say('本段热调记录已满，请重新起飞。',true);return false;}
      S.live.pending=p;
      say('下一接收帧应用 · 本段会保存热调事件');
    } else say('已应用到下一次飞行');
    S.applied=p; syncDraft();return true;
  }
  function safely(fn) {
    try{return fn();}catch(e){say(e.message||String(e),true,5200);}
  }
  const pitchButton=axis=>{S.axis=axis;fields();score();S.dirty=true;};
  $('axes').onclick=e=>{
    const el=e.target.closest('button');if(!el) return;
    pitchButton(+el.dataset.index);
    if(S.mode==='lab' && S.a && ['step','load','sweep','punch'].includes(S.a.record.name) && S.axis!==S.a.record.axis)
      say('现在查看'+labels[S.axis]+'。按“重录 A”可把激励换到此轴。');
  };
  $('page').onclick=e=>{const b=e.target.closest('button');if(b) {S.page=b.dataset.page;fields();}};
  $('undo').onclick=()=>{if(S.history.length) replaceDraft(S.history.pop(),false);};
  $('factory').onclick=()=>{replaceDraft(L.defaults());say('已载入默认值，尚未应用或保存');};
  $('save').onclick=()=>safely(()=>{
    const p=L.validate(S.draft);
    if(save('profile',p)) {S.saved=p;syncDraft();say('已保存供下次启动，当前飞行保持原配置');}
  });
  $('apply').onclick=()=>safely(apply);
  $('clone').onclick=()=>{if(S.a)replaceDraft(S.a.record.profile);};
  function resize() {
    for(const id of ['scene','osd','plot']) L.pixelSize($(id));
    S.dirty=true;
  }
  new ResizeObserver(resize).observe($('viewport'));
  new ResizeObserver(resize).observe($('graphWrap'));
  window.addEventListener('resize',resize);
  function layout() {
    const lab=S.mode==='lab',free=S.mode==='free',demo=S.mode==='demo';
    $('desk').classList.toggle('labMode',lab);
    press($('free'),!lab);press($('lab'),lab);
    $('flightbar').hidden=!free;$('playbar').hidden=free;
    $('view').hidden=!S.b;$('fromDemo').hidden=!demo;
    $('labSetup').hidden=!lab;$('compare').hidden=!lab;
    $('quick').hidden=lab;$('applyArea').hidden=lab;$('tune').hidden=!S.aside;
    $('diagnostics').hidden=!S.diag;press($('diagToggle'),S.diag);press($('diagPlay'),S.diag);
    $('inspect').hidden=!S.b;
    $('tuneTitle').textContent=lab?'编辑 B':'飞控调参';
    $('demo').hidden=!!S.live;
    $('replayLast').hidden=!!S.live || !S.last;
    $('takeoff').hidden=!S.live || S.radio.source!=='keys';
    $('arm').classList.toggle('danger',!!S.live);
    $('arm').innerHTML=ico('power')+(S.live?'上锁':'解锁')+' <kbd>空格</kbd>';
    $('play').innerHTML=ico(S.playing?'pause':'play');
    $('runA').disabled=S.busy;$('play').disabled=S.busy;
    $('timeline').disabled=S.busy;
    $('test').disabled=S.busy;
    $('state').textContent=scene.gl?'':'兼容绘制 · WebGL2 不可用';
    fields();resize();
  }
  function hudState() {
    if(S.mode==='free') {
      const row=S.live?.trace.row(S.live.trace.length-1) || S.held || initialRow;
      return [{row,flag:S.live?(S.live.record.frames.length<L.RX*L.MAX_SEC?'●  飞行录制':'飞行中 · 录制已满'):
        S.reason || '已上锁 · 预览',armed:!!S.live}];
    }
    if(!S.a) return [{row:initialRow,flag:'准备重飞'}];
    const frame=(f,tag)=>{
      const row=f.trace.at(S.time) || initialRow;
      return {row,tag,axis:S.axis,flag:S.mode==='demo'?'航线重飞':L.cases[f.record.name],
        finished:f.craft.time<=S.time+.0001?f.craft.stop:''};
    };
    const a=frame(S.a,S.mode==='demo'?'':'A');
    if(!S.b || $('view').value==='A') return [a];
    const b=frame(S.b,'B');
    return $('view').value==='B'?[b]:[a,b];
  }
  function render() {
    const frames=hudState(),v=S.view,one=L.pose(frames[0].row);
    const two=frames[1]?L.pose(frames[1].row):null;
    scene.draw(one.pos,one.q,v.tilt,v.fov,two?L.camera(two.pos,two.q,v.tilt):null);
    const guide=v.guide && (S.live||S.mode==='demo') && scene.last?{camera:scene.last,fov:v.fov}:null;
    L.hud($('osd'),frames,'ACRO',v.hud,v.sticks,guide);
    if(S.audio.on) S.audio.update(S.playing||S.live?frames[0].row:null);
    if(!S.live && S.mode!=='free') {
      $('timeline').value=S.time;fill($('timeline'));txt('elapsed',num(S.time,2));
    }
    S.dirty=false;
  }
  function overlay(message='') {
    $('overlap').hidden=!message;txt('overlap',message);
  }
  // Secondary UI (experiments and hardware) is attached below.

  const metricList=[['overshoot','超调 %',1],['rebound','回弹 °/s',1],['steady','稳态偏差 °/s',2],
    ['delay','延迟 ms',2],['hz','机体谱峰 Hz',1],['error','误差 RMS °/s',2],['sat','饱和 %',1]];
  function score() {
    const a=S.a,b=S.b;
    if(!a||S.busy) {$('scores').hidden=true;return;}
    S.statsA=L.stats(a,S.axis);S.statsB=b?L.stats(b,S.axis):null;
    const A=S.statsA,B=S.statsB;
    $('scores').hidden=false;
    $('scores').innerHTML='<table><thead><tr><th>'+labels[S.axis]+'</th><th>A</th>'+(b?'<th>B</th>':'')+'</tr></thead><tbody>'+
      metricList.map(([key,label,d])=>'<tr><td>'+label+'</td><td>'+num(A[key],d)+'</td>'+
        (b?'<td>'+num(B[key],d)+'</td>':'')+'</tr>').join('')+'</tbody></table>';
    if(b) {
      const key=diff(a.record.profile,b.record.profile)[0];
      const desc=L.label(key)+' '+get(a.record.profile,key)+' → '+get(b.record.profile,key)+'。';
      let text=desc;
      if(A.stop || B.stop) text+=[A,B].map((s,i)=>(i?'B':'A')+' '+num(s.duration,2)+' s '+(s.stop||'完成')).join('，')+'。截断后的画面停在末帧，统计时长不同。';
      else if(A.rebound!==null && B.rebound!==null) text+='回中反向峰值 '+num(A.rebound)+' → '+num(B.rebound)+'°/s，超调 '+num(A.overshoot)+' → '+num(B.overshoot)+'%。';
      else if(A.steady!==null && B.steady!==null) text+='扰动末段的平均绝对偏差 '+num(A.steady,2)+' → '+num(B.steady,2)+'°/s。';
      else text+=labels[S.axis]+'跟踪误差 RMS '+num(A.error,2)+' → '+num(B.error,2)+'°/s。';
      if(A.clip || B.clip) text+='陀螺仪量程已截顶。';
      S.finding=text;txt('finding',text);
    } else txt('finding',A.stop?'A 在 '+num(A.duration,2)+' s '+A.stop+'。':'');
  }
  function plotFrame() {
    if(!S.diag || S.immersive) return;
    const t=S.live?.trace??S.a?.trace??(S.mode==='free'?S.heldTrace:null);
    if(!t?.length) {
      plot.draw('track',S.axis,null);txt('readout','解锁起飞后查看实时数据。');return;
    }
    const time=S.mode==='free'?(t.length-1)/t.rate:S.time;
    const tb=S.b?.trace,pick=$('inspect').value,channel=$('channel').value;
    const dual=S.b && ['center','max','expo'].some(k=>S.a.record.profile[AXES[S.axis]][k]!==S.b.record.profile[AXES[S.axis]][k]);
    const units=plot.draw(channel,S.axis,t,tb,pick,time,Number($('zoom').value),S.mode==='free',dual);
    const row=(tb && pick==='b'?tb:t).at(time);
    if(!row) return;
    const a=S.axis;
    const sel=channel==='motor'?'红带表示饱和  ':
      channel==='fft'?'Hann 窗 · 12–450 Hz  ':'';
    let extra='';
    if(channel==='pid') extra='  '+['P','I','D','FF'].map((k,i)=>k+' '+num(row[27+i*3+a])).join('  ');
    if(channel==='pose') extra='  R / P / Y  '+L.euler(row.slice(7,11)).map(v=>num(v)+'°').join('  ');
    if(channel==='motor') extra='  '+[...row.slice(39,43)].map((v,i)=>'M'+(i+1)+' '+num(v*100,0)+'%').join('  ');
    txt('readout',sel+(tb?pick.toUpperCase()+'  ':'')+num(row[0],4)+' s  '+labels[a]+
      '  目标 '+num(row[18+a])+'  反馈 '+num(row[21+a])+'  误差 '+num(row[24+a])+' °/s'+extra+
      '  ·  '+(t.rate/1000)+' kHz  '+(units??'')+(row[62]?'  量程截顶':''));
  }
  function playback(on) {
    S.playing=on;S.dirty=true;
    $('play').innerHTML=ico(on?'pause':'play');
    if(on && S.time>=S.duration-.00001) S.time=0;
  }
  function seek(t) {
    if(S.busy || S.mode==='free') return;
    playback(false); S.time=clamp(t,0,S.duration);S.dirty=true;
  }
  function summary(record) {
    const names={step:'0.5 s 给杆，0.9 s 回中',load:'0.5–1.7 s 恒定外力矩',sweep:'1.5 → 24 Hz 扫频',
      punch:'82% 油门下连续换向',course:'12 道门 · 32 s 固定输入',hover:'10 s 固定油门',roll:'横滚满杆后回中',live:'已录输入 · '+num(record.frames.length/L.RX,2)+' s'};
    const axis=['step','load','sweep','punch'].includes(record.name)?labels[record.axis]+' · ':'';
    txt('summary',axis+names[record.name]+' · 种子 '+record.initial.seed);
  }
  async function run(record,b=null,autoplay=true) {
    const token=++S.token;
    S.busy=true;playback(false);S.time=0;S.duration=record.frames.length/L.RX;
    S.a=new L.Flight(record);S.b=b?new L.Flight(b):null;
    S.statsA=S.statsB=null;S.finding='';
    $('inspect').value='a';$('view').value='split';$('scores').hidden=true;
    $('speed').value=record.name==='step'?'0.25':'1';
    $('timeline').max=S.duration;
    txt('end',num(S.duration,2)+' s');summary(record);
    txt('finding','');layout();
    const flights=[S.a,S.b].filter(Boolean);
    const total=record.frames.length*L.DIV;
    const start=performance.now();
    // Cooperatively yield to input and paint on long simulations. Even
    // during fast-forward, every 250 us sample goes through the controller.
    while(flights.some(f=>!f.done)) {
      if(S.token!==token) return;
      const deadline=performance.now()+11;
      do {
        for(const f of flights) if(!f.done) f.runTo(f.craft.tick+512);
      } while(performance.now()<deadline && flights.some(f=>!f.done));
      if(performance.now()-start>220) {
        const ratio=Math.min(...flights.map(f=>f.done?1:f.craft.tick/total));
        overlay('按输入重飞  '+Math.floor(100*ratio)+'%');
      }
      if(flights.some(f=>!f.done)) await new Promise(resolve=>setTimeout(resolve,0));
    }
    if(S.token!==token) return;
    S.duration=Math.max(...flights.map(f=>f.craft.time));S.busy=false;
    $('timeline').max=S.duration;txt('end',num(S.duration,2)+' s');
    overlay();score();layout();S.time=0;playback(autoplay);
  }
  function chooseA(name,source,example=false) {
    if(name==='live' && !S.last) {
      $('test').value=S.a?.record.name||'step';say('先完成一次飞行，或在“数据”中载入记录。',true);return;
    }
    const t=name==='live'?S.last:L.recipe(name,S.axis,source,S.settings);
    if(name==='live') S.axis=t.axis;
    if(name==='roll') S.axis=0;
    S.history=[];S.draft=structuredClone(t.profile);
    $('tune').scrollTop=0;
    $('test').value=name;
    if(example) {
      const key=AXES[S.axis]+'.d';
      set(S.draft,key,get(t.profile,key)===0?30:0);
      run(t,L.comparison(t,S.draft).b);
    } else run(t);
  }
  function enterLab(name='step',example=false) {
    if(S.live) stopLive('已上锁');
    S.radio.clearKeys();S.lock.reset();
    S.mode='lab';S.aside=true;S.diag=true;S.page='pid';S.reason='';
    $('channel').value='track';$('zoom').value='0';S.axis=1;
    chooseA(name,S.applied,example);
  }
  function demo() {
    if(S.live) stopLive('已上锁');
    S.radio.clearKeys();S.lock.reset();S.mode='demo';S.diag=false;S.aside=false;
    S.draft=structuredClone(S.applied);S.history=[];
    run(L.recipe('course',1,L.defaults()));
  }
  function reset() {
    if(S.live) stopLive('已上锁');
    S.token++;S.busy=false;playback(false);
    if(S.mode!=='free') {
      S.aside=true;S.diag=false;S.history=[];S.draft=structuredClone(S.applied);
    }
    S.held=null;S.heldTrace=null;S.mode='free';S.reason='';S.a=S.b=null;S.time=0;
    $('tune').scrollTop=0;
    S.lock.reset();S.radio.clearKeys();$('scores').hidden=true;
    overlay();layout();
  }
  function toggleDiag() {S.diag=!S.diag;layout();}
  $('diagToggle').onclick=$('diagPlay').onclick=toggleDiag;
  $('sideToggle').onclick=()=>{S.aside=!S.aside;layout();};
  $('free').onclick=()=>{if(S.mode!=='free') reset();};
  $('fromDemo').onclick=$('reset').onclick=reset;
  $('demo').onclick=demo;
  $('lab').onclick=()=>{if(S.mode!=='lab') enterLab(S.last?'live':'step');};
  $('tryAB').onclick=()=>enterLab('step',true);
  $('replayLast').onclick=()=>enterLab('live');
  $('flyB').onclick=()=>{
    if(!S.b || S.busy || diff(S.draft,S.b.record.profile).length) return;
    S.applied=L.validate(S.b.record.profile);reset();say('B 已应用到自由飞行。空格解锁后试飞。');
  };
  $('test').onchange=()=>chooseA($('test').value,S.applied);
  $('runA').onclick=()=>safely(()=>{
    if($('test').value==='live') chooseA('live',S.applied);
    else chooseA($('test').value,L.validate(S.draft));
  });
  $('compareB').onclick=()=>safely(()=>{
    const pair=L.comparison(S.a.record,S.draft);
    run(pair.a,pair.b);
  });
  $('suggest').onclick=()=>safely(()=>{
    const t=S.a.record,opt=({step:'d',load:'i',sweep:'ff',punch:'tpa',roll:'p',course:'p',hover:'gyroHz',live:'p'})[t.name];
    S.axis=['roll','step','load','sweep','punch'].includes(t.name)?t.axis:S.axis;
    S.page=opt==='tpa'||opt==='gyroHz'?'filter':'pid';
    const key=S.page==='pid'?AXES[S.axis]+'.'+opt:opt;
    const val=({d:0,i:0,ff:0,p:15,tpa:0,gyroHz:35})[opt];
    const edit=structuredClone(t.profile);
    set(edit,key,get(edit,key)===val?({d:35,i:75,ff:120,p:48,tpa:65,gyroHz:250})[opt]:val);
    replaceDraft(edit);
    run(t,L.comparison(t,edit).b);
  });
  $('play').onclick=()=>{if(!S.busy)playback(!S.playing);};
  $('timeline').oninput=()=>seek(Number($('timeline').value));
  $('plot').onpointerdown=e=>{
    if(S.mode==='free'||$('channel').value==='fft') return;
    $('plot').setPointerCapture(e.pointerId);seek(plot.pointer(e));
  };
  $('plot').onpointermove=e=>{
    if($('plot').hasPointerCapture(e.pointerId)) seek(plot.pointer(e));
  };
  for(const k of ['view','inspect','zoom','channel','speed']) $(k).onchange=()=>{S.dirty=true;};

  function startLive() {
    if(S.mode!=='free' || S.live || $('dialog').open) return;
    const start=L.init('ground',S.settings.seed);
    start.noise=S.settings.noise;start.resonance=S.settings.resonance;
    const record=L.tape('live',S.axis,S.applied,start);
    const trace=new L.Trace(1000);
    S.live={record,trace,craft:new L.Craft(S.applied,start,trace),acc:0,frame:null,pending:null};
    S.held=S.heldTrace=null;S.reason='';
    S.frames=[];S.latency=[];S.generation++;S.sampledAt=null;wall=performance.now();
    $('scores').hidden=true;
    S.radio.clearKeys();commandAt=null;overlay();layout();
    say(S.radio.source==='keys'?'已解锁 · 按 T 练习起飞，或 W 手动加油':'已解锁 · 轻推油门起飞');
  }
  function stopLive(reason) {
    const live=S.live;S.lock.reset();S.radio.clearKeys();
    if(!live) return;
    if(live.record.frames.length) {
      live.record.ticks=Math.min(live.craft.tick,live.record.frames.length*L.DIV);
      S.last=live.record;
    }
    S.held=live.trace.row(live.trace.length-1); S.heldTrace=live.trace;
    S.live=null;S.reason=reason;S.audio.update(null);layout();
    $('arm').title=reason+' · '+num(live.craft.time,3)+' s';
    if(live.craft.stop) overlay(reason+' · 按 R 复位');
    else say(reason+' · 已保留输入，可进入对比实验',reason.includes('失联'));
  }
  function pollArm(now,manual=false) {
    if(S.mode!=='free' || $('dialog').open || document.hidden || !document.hasFocus() || S.live?.craft.stop) return;
    const frame=S.radio.sample(now);
    const change=S.lock.update(frame,manual);
    if(change==='on') startLive();
    if(change==='lost') stopLive('输入失联，已上锁');
    if(change==='off') stopLive('已上锁');
    if(change==='high') say('油门请先降到 5% 以下，再重新拨动 ARM 或按空格。',true);
    if(manual && !change) say(!frame?'未收到有效输入，请检查设备或切换为键盘':'请使用已映射的 ARM 开关，先关后开。',true);
    return frame;
  }
  function advanceLive(ms,frame) {
    const live=S.live;
    if(!live || !frame) return;
    live.acc+=ms*L.HZ/1000;
    const c=live.craft;
    while(live.acc>=1 && !c.stop) {
      if(c.tick%L.DIV===0) {
        const r=live.record,recording=r.frames.length<L.MAX_SEC*L.RX;
        if(live.pending) {
          c.fc.apply(live.pending);
          if(recording) r.changes.push({at:r.frames.length,profile:live.pending});
          live.pending=null;
        }
        const u=S.radio.source==='keys'?S.radio.keyStep(1/L.RX):frame.rc;
        if(live.takeoff!==undefined) {
          u[3]=live.takeoff<93?.3785:live.takeoff<310?.2205:L.hover();
          if(++live.takeoff>310) delete live.takeoff;
        }
        if(commandAt!==null) { S.sampledAt=commandAt;commandAt=null; }
        live.frame=[...u,0,0,0];
        if(recording) {
          r.frames.push(live.frame);
          if(r.frames.length===L.MAX_SEC*L.RX) say('已录满 120 s，继续飞行只更新实时曲线');
        }
      }
      c.step(live.frame);live.acc--;
    }
    S.dirty=true;
    if(c.stop) stopLive(c.stop);
  }
  function takeoff() {
    if(!S.live || S.radio.source!=='keys') return;
    if(S.live.craft.airborne || S.live.takeoff!==undefined || S.radio.keyRC[3]>.05)
      return say('练习起飞需停在地面，油门低于 5%。按 R 可重新开始。');
    S.live.takeoff=0;commandAt=performance.now();
    say('正在给出 1.24 s 起飞油门 · 随时按 W / S 接管');
  }
  $('takeoff').onclick=takeoff;
  $('arm').onclick=()=>pollArm(performance.now(),true);
  window.addEventListener('blur',()=>{
    S.radio.clearKeys();S.lock.reset();
    if(S.live)stopLive('窗口失焦，已上锁');
  });
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden) {
      if(S.live) stopLive('页面隐藏，已上锁');
      playback(false);S.lock.reset();
    }
  });
  window.addEventListener('gamepaddisconnected',e=>{
    if(S.radio.source==='gp'+e.gamepad.index){S.lock.reset();if(S.live)stopLive('手柄失联，已上锁');}
  });
  navigator.hid?.addEventListener('disconnect',e=>{
    if(e.device===S.radio.hid){
      S.radio.invalidate();S.radio.hid=null;
      if(S.radio.source==='hid'){S.lock.reset();if(S.live)stopLive('HID 失联，已上锁');}
    }
  });
  function immersion(on) {
    S.immersive=on;
    $('desk').classList.toggle('immersive',on);$('exitFull').hidden=!on;
    resize();
    if(on && !document.fullscreenElement) document.documentElement.requestFullscreen?.().catch(()=>say('已进入窗口沉浸模式，按 F 恢复'));
    if(!on && document.fullscreenElement) document.exitFullscreen().catch(()=>{});
  }
  $('full').onclick=()=>immersion(true);$('exitFull').onclick=()=>immersion(false);
  document.addEventListener('fullscreenchange',()=>{if(!document.fullscreenElement&&S.immersive)immersion(false);});
  $('audio').onclick=async()=>{
    try {
      const on=await S.audio.toggle();
      $('audio').innerHTML=ico(on?'sound':'mute');press($('audio'),on);S.dirty=true;
    } catch {say('当前浏览器无法启用电机音效',true);}
  };
  const movement=new Set(['KeyW','KeyS','KeyA','KeyD','ArrowDown','ArrowUp','ArrowLeft','ArrowRight','ShiftLeft','ShiftRight','KeyX']);
  let commandAt=null;
  document.addEventListener('keydown',e=>{
    if(e.ctrlKey || e.altKey || e.metaKey || $('dialog').open || e.isComposing) return;
    if(e.code==='Escape'&&S.immersive) {immersion(false);return;}
    if(e.target.matches('input[type=number],select,textarea') && !S.immersive) return;
    if(e.code==='Space' && e.target.matches('button:focus-visible') && !S.live && !S.immersive) return;
    if(movement.has(e.code) && S.mode==='free' && S.radio.source==='keys') {
      e.preventDefault();S.radio.keyFlags.add(e.code);
      if(S.live && (e.code==='KeyW'||e.code==='KeyS')) delete S.live.takeoff;
      if(S.live && !e.repeat) commandAt=performance.now();
      return;
    }
    if(e.repeat) return;
    switch(e.code) {
      case 'Space':
        e.preventDefault();
        if(S.mode==='free') pollArm(performance.now(),true);
        else if(!S.busy) playback(!S.playing);
        break;
      case 'KeyR':reset();break;
      case 'KeyT':takeoff();break;
      case 'KeyF':immersion(!S.immersive);break;
      case 'KeyG':S.aside=!S.aside;layout();break;
      case 'KeyV':toggleDiag();break;
      case 'KeyH':
        if(S.live && S.radio.source==='keys') {
          delete S.live.takeoff;S.radio.keyRC[3]=L.hover();commandAt=performance.now();
          say('油门 26.65% · 不自动定高或回正');
        }
        break;
      case 'Backspace':
        if(S.mode==='free'&&S.radio.source==='keys') {
          if(S.live) delete S.live.takeoff;
          S.radio.keyRC[3]=0;e.preventDefault();
        }
        break;
    }
  });
  document.addEventListener('keyup',e=>S.radio.keyFlags.delete(e.code));
  document.addEventListener('pointerdown',e=>{
    if(!e.target.matches('input,select') && document.activeElement?.matches('input,select')) document.activeElement.blur();
  });
  let prevMs=0,prevPlot=-Infinity,prevStatus=-Infinity,count=0,epoch=0;
  let wall=performance.now();
  // A receiver timer also advances live time between repaints. These calls
  // share one monotonic cursor, never two competing time accumulators.
  function pump() {
    const now=performance.now(),dt=Math.max(0,now-wall);wall=now;
    if(S.live && dt>250) stopLive('刷新中断 '+Math.round(dt)+' ms，已上锁');
    if(S.mode==='free' && !document.hidden && !$('dialog').open && (S.live || S.radio.source!=='keys')) {
      const existed=!!S.live;
      const sample=pollArm(now);
      if(S.live && existed) advanceLive(dt,sample);
    }
  }
  setInterval(pump,4);
  function tick(now) {
    const dt=Math.max(0,now-(prevMs||now));prevMs=now;
    pump();
    if(S.playing && !S.busy) {
      S.time=Math.min(S.duration,S.time+Math.min(100,dt)*.001*Number($('speed').value));
      S.dirty=true;
      if(S.time>=S.duration) playback(false);
    }
    if(S.dirty) {
      render();
      if(S.live) {
        if(S.frames.length<7200 && dt>0) S.frames.push(dt);
        if(S.sampledAt!==null) {
          if(S.latency.length<2048) S.latency.push(performance.now()-S.sampledAt);
          S.sampledAt=null;
        }
      }
      if(!S.busy && (now-prevPlot>32 || (!S.playing&&!S.live))) {plotFrame();prevPlot=now;}
    }
    if($('dialog').open && S.refreshModal) S.refreshModal(now);
    if(!epoch) epoch=now;
    count++;
    if(now-prevStatus>450) {
      const live=S.live;
      const state=live?'实时 · '+num(live.craft.time,1)+' s':
        S.busy?'重算中':S.mode==='demo'?'默认机型 · 航线重飞':S.mode==='lab'?'同杆量 · '+(S.b?'A / B':'A'):
        S.last?'已保留 '+num(S.last.frames.length/L.RX,1)+' s 输入':'ACRO · 五寸机';
      txt('state',(scene.gl?'':'兼容绘制 · ')+state);
      if(now-epoch>=450) {
        txt('fps',S.live||S.playing?Math.round(count*1000/(now-epoch))+' FPS':S.busy?'计算中':'已静置');count=0;epoch=now;
      }
      prevStatus=now;
    }
    requestAnimationFrame(tick);
  }
  window.addEventListener('error',e=>{
    if(S.live)stopLive('已上锁');
    overlay('运行异常 · '+e.message);
  });
  window.addEventListener('unhandledrejection',e=>{
    S.busy=false;playback(false);overlay('无法完成操作 · '+(e.reason?.message||'请重试'));layout();
  });
  // Dialogs run while the live craft is disarmed.

  function modal(title,html,wide=false) {
    if(S.live) stopLive('打开设置，已上锁');
    if(S.playing) playback(false);
    S.radio.clearKeys();S.lock.reset();S.refreshModal=null;
    txt('dialogTitle',title);$('dialog').classList.toggle('wideModal',wide);
    $('content').innerHTML=html+'<div id="modalError" role="alert"></div>';
    if(!$('dialog').open) $('dialog').showModal();
    $('dialog').scrollTop=0;
  }
  const close=()=>$('dialog').close();
  $('close').onclick=close;
  $('dialog').addEventListener('close',()=>{S.refreshModal=null;S.lock.reset();S.dirty=true;});
  const error=e=>txt('modalError',e.message||String(e));
  $('help').onclick=$('keys').onclick=()=>modal('飞行指南',`
    <h3>用遥控器飞</h3><p>将 Jumper T20 上的模拟模型设为内外 RF 关闭，开机后用数据线连接电脑，选择 USB Joystick。点“连接遥控器”，按会话提示校准四个轴。先把油门拉到底，拨动 ARM 或按空格。</p>
    <h3>用键盘飞</h3>
    <ol><li>按空格解锁，再按 T 练习起飞。它只给出一段 1.24 秒的油门输入，可随时用 W / S 接管。手动时长按 W 将油门推到约 30%，用 S 修正，H 直接给 26.65% 油门。惯性、倾斜和压降仍会引起升降。</li>
    <li>上箭头向前压机头，下箭头抬头，左右箭头横滚，A / D 偏航。按 X 微调，按 Shift 可打满杆。松手停止转动，反打才能回平。</li>
    <li>退格切断键盘油门。空格上锁并保留输入，R 回到预览，F 沉浸全屏，G 切换调参台，V 显示诊断。失焦会停止飞行。</li></ol>
    <h3>做一次单变量实验</h3>
    <p>点“体验回弹对比”，保持俯仰 P、I、FF 不变，仅改变 D。拖到 0.90 s 后看反向峰值。用“还原 A”清掉编辑差异，再改一个值重飞 B。点“重录 A”可把编辑值设为当前实验的新基准。回到自由飞行会保留原飞行配置。</p>
    <p>每次解锁自动录前 120 秒。上锁后在“对比实验”选择“我的飞行”。改参事件会原样回放，单变量比较请用未中途改参的记录。记录仅在内存保存，可用“数据”导出。</p>
    <p>实验为本地仿真。请勿把参数当作真机安全配置。程序不访问串口，也不写飞控。</p>`);
  $('machine').onclick=()=>modal('Kestrel 5 · 仿真假设',`
    <p>五寸四旋翼，X 型布局，6S 电池。数值用于模拟典型动力响应，尚无真机标定。</p>
    <table><tbody>
    <tr><td>起飞质量 / 对角轴距</td><td>680 g / 222 mm</td></tr>
    <tr><td>转动惯量 Ixx / Iyy / Izz</td><td>2.25 / 2.70 / 4.35 × 10⁻³ kg·m²</td></tr>
    <tr><td>全压单桨峰值 / 静态推重比</td><td>${L.model.thrustN} N / ${num(4*L.model.thrustN/(L.model.mass*L.model.gravity),2)} ∶ 1</td></tr>
    <tr><td>满速 / 升速和降速时间常数</td><td>26500 rpm / 15 和 19 ms</td></tr>
    <tr><td>电池开路电压 / 内阻 / 压降滞后</td><td>24.6 V / 32 mΩ / 28 ms</td></tr>
    <tr><td>闭环频率 / 模拟接收帧率</td><td>4000 Hz / 250 Hz</td></tr>
    <tr><td>陀螺仪 / 相机</td><td>16 位，约 ±2000°/s / 刚性针孔</td></tr>
    </tbody></table>
    <p>Betaflight 4.5.1 核心、模拟接收机与 ESC，未运行完整固件或连接真机。传感器噪声、旋翼失衡与可选 195 Hz 模态只进入测量。拍摄没有额外抖动、滚动快门或曝光模糊，视频可能混叠。门架、机库和集装箱参与碰撞。远景和场边小物件为视觉参照。</p>
    <p>航迹 FPV v${L.version} · GPLv3+ · 项目归属与对应源码见 SOURCES.md。</p>`);
  $('metricsHelp').onclick=()=>modal('读懂这次实验',`
    <p>指标从日志计算，A、B 各自使用实际飞完的时间。破折号表示窗口不足、目标太小或该实验不适用。横轴用仿真秒；图上拖动光标可以定位到同一机载画面。</p>
    <h3>阶跃与回中</h3><p>仅对受激轴计算。以 0.78–0.90 s 的目标平均值为基准，取 0.50–0.90 s 滤后陀螺仪高于目标的最大百分比。回弹是 0.90–1.22 s 最大反向角速度。延迟是反馈与目标首次达到基准 50% 的时间差。</p>
    <h3>稳态偏差与扫频</h3><p>阶跃在 0.78–0.90 s，扰动在 1.40–1.70 s，取目标与滤后反馈的平均绝对差。扫频取 0.55–4.00 s，在 0–80 ms 内找归一化互相关峰，表示频带综合延迟。</p>
    <h3>频谱与饱和</h3><p>频谱图显示光标前最多 4096 点、去均值的 Hann 窗幅度。机体谱峰只看阶跃 1.1 s 后、持续扰动 1.9 s 后或悬停尾段，取 12–450 Hz 中幅度至少 0.35°/s 且单格功率占比超过 3.5% 的最大峰。仅有谱峰不能认定 PID 自激。</p>
    <p>误差 RMS 取全段。混控范围 ≥ 1、输出到顶或轴总量到限的任一采样计作饱和。电机图的红色条带标明这些采样。输入、控制项、姿态和频谱可切换 A / B 明细。</p>`);
  function control(id,name,v,min,max,step) {
    return '<div class="field"><div><label for="'+id+'">'+name+'</label>'+
      '<input type="range" aria-label="'+name+' 滑块" id="'+id+'Slider" value="'+v+'" min="'+min+'" max="'+max+'" step="'+step+'"></div>'+
      '<input type="number" id="'+id+'" value="'+v+'" min="'+min+'" max="'+max+'" step="'+step+'"></div>';
  }
  function pair(id,cb=()=>{}) {
    const range=$(id+'Slider'),num=$(id);
    range.oninput=()=>{num.value=range.value;fill(range);cb(+num.value);};
    num.oninput=()=>{if(num.validity.valid && num.value!=='') {range.value=num.value;fill(range);cb(+num.value);}};
    fill(range);
  }
  $('settings').onclick=()=>{
    const v=S.view;
    modal('机载相机',control('tilt','安装仰角 · °',v.tilt,-15,60,1)+
      control('fov','水平视场角 · °',v.fov,65,140,1)+`
      <div class="row"><label><input type="checkbox" id="hud" ${v.hud?'checked':''}> 飞行仪表</label>
      <label><input type="checkbox" id="sticks" ${v.sticks?'checked':''}> 摇杆位置</label>
      <label><input type="checkbox" id="guide" ${v.guide?'checked':''}> 航门引导</label></div>
      <p>俯仰、翻滚和偏航均来自模拟机体。相机不跟随平滑，不放大抖动。修改立即预览。</p>
      <div class="row end"><button id="camDefault">重置相机</button><button id="camStore" class="primary">保存相机</button></div>`);
    for(const k of ['tilt','fov']) pair(k,x=>{v[k]=x;S.dirty=true;});
    for(const k of ['hud','sticks','guide']) $(k).onchange=()=>{v[k]=$(k).checked;S.dirty=true;};
    $('camDefault').onclick=()=>{S.view={tilt:15,fov:105,hud:true,sticks:true,guide:true};S.dirty=true;$('settings').click();};
    $('camStore').onclick=()=>{if(save('camera',S.view))close();};
  };
  $('options').onclick=()=>{
    const s=S.settings;
    modal('实验条件',`<label for="seed">随机种子</label><input type="number" min="1" max="4294967295" id="seed" value="${s.seed}">`+
      control('noise','传感器噪声倍率',s.noise,0,8,.25)+control('resonance','195 Hz 安装模态强度',s.resonance,0,8,.25)+
      control('amount','实验激励倍率',s.amount,.25,2,.05)+`
      <p>1 倍阶跃为 38% 杆量，持续扰动为 48 mN·m，扫频为 32% 杆量。倍率也影响拉升与转向的转向杆量。噪声与模态只影响传感器。重飞 B 永远继承 A 的初态、种子和扰动。</p>
      <p>更改将重建当前预设的 A，并沿用到下次自由飞行。载入的飞行记录保留原始条件。</p>
      <div class="row end"><button class="primary" id="experimentApply">应用条件</button></div>`);
    for(const id of ['noise','resonance','amount']) pair(id);
    $('experimentApply').onclick=()=>{
      const result={};
      for(const id of Object.keys(S.settings)) {
        if(!$(id).validity.valid || $(id).value==='') return error(new Error('请检查数值范围与步长'));
        result[id]=+$(id).value;
      }
      S.settings=result;close();
      if($('test').value!=='live') chooseA($('test').value,S.a?.record.profile??S.applied);
    };
  };
  function download(filename,parts,type) {
    const u=URL.createObjectURL(new Blob(parts,{type})),link=document.createElement('a');
    link.href=u;link.download=filename;link.click();setTimeout(()=>URL.revokeObjectURL(u),45000);
  }
  $('logs').onclick=()=>{
    modal('记录与日志',`
      <p>导出只含模拟杆量、扰动、配置与初态。JSON 可重新计算，CSV 是诊断数据，不是 Blackbox。记录不包含 USB 身份、设备序列号或本机路径。</p>
      <div class="row"><button id="pack">导出重飞 JSON</button><button id="csvA">A · CSV</button>
      <button id="csvB" ${S.b?'':'disabled'}>B · CSV</button></div>
      <h3>从本地记录重飞</h3><input type="file" id="import" accept=".json,application/json">
      <p>仅在当前浏览器内计算，最大 8 MiB / 120 秒。载入不会覆盖已保存的机型参数。</p>`);
    $('pack').disabled=$('csvA').disabled=S.busy||!S.a;
    $('csvB').disabled=S.busy||!S.b;
    $('pack').onclick=()=>download('航迹_重飞记录.json',[JSON.stringify({record:S.a.record,compare:S.b?.record.profile??null})],'application/json');
    for(const name of ['A','B']) $('csv'+name).onclick=()=>download('航迹_仿真日志_'+name+'.csv',L.csv((name==='A'?S.a:S.b).trace),'text/csv');
    $('import').onchange=async e=>{
      try {
        const f=e.target.files[0];if(!f) return;
        if(f.size>8388608) throw Error('文件过大');
        const data=JSON.parse(await f.text());
        const record=L.validateTape(data.record), b=data.compare?L.comparison(record,data.compare).b:null;
        S.last=record;S.axis=record.axis;S.mode='lab';S.aside=S.diag=true;
        S.history=[];S.draft=structuredClone(b?.profile??record.profile);
        $('test').value=record.name;$('channel').value='track';$('zoom').value='0';close();
        run(record,b);
      } catch(e) {error(e);}
    };
  };
  $('fps').onclick=()=>{
    const times=S.frames,lat=S.latency;
    const pct=(values,p)=>values.length?num([...values].sort((a,b)=>a-b)[Math.floor((values.length-1)*p)],2):'—';
    const fps=times.length*1000/times.reduce((a,b)=>a+b,0);
    modal('最近一次自由飞行',`
      <table><tbody>
      <tr><td>绘制路径</td><td>${scene.gl?'WebGL 2':'Canvas 2D'}</td></tr>
      <tr><td>实际画布尺寸</td><td>${$('scene').width} × ${$('scene').height} px</td></tr>
      <tr><td>有效帧间隔 / 平均频率</td><td id="perfFrames">${times.length} / ${num(fps,1)} FPS</td></tr>
      <tr><td>帧间隔 P50 / P95</td><td id="perfFrameTime">${pct(times,.5)} / ${pct(times,.95)} ms</td></tr>
      <tr><td>键盘事件数</td><td id="perfEvents">${lat.length}</td></tr>
      <tr><td>按键至画面提交 P50 / P95</td><td id="perfLatency">${pct(lat,.5)} / ${pct(lat,.95)} ms</td></tr>
      </tbody></table>
      <p>统计实际绘制时的动画帧间隔，最多 7200 帧。按键延迟从页面接收非重复按下事件算起，经过接收帧采样和闭环运算，到首次绘制提交为止。合并在同一采样前的按键取最后一个。</p>
      <p>不含 USB 传输、键盘硬件、显示器扫描及像素响应，不能当作手到画面的总延迟。没有样本时显示破折号。打开此面板会上锁。</p>`);
  };
  // Input setup

  $('radio').onclick=()=>{
    const r=S.radio;
    const names=['横滚 →','俯仰 ↑','偏航 →','油门 ↑'];
    modal('遥控器与轴校准',`
      <p>Jumper T20 选择独立模拟模型，关闭内外 RF。用 USB 数据线连接，选择 Joystick。先试系统手柄，若 Windows 未列出完整轴，再用 EdgeTX Classic 直连。</p>
      <div class="row"><select id="device" aria-label="输入设备"></select><button id="scan">刷新</button><button id="usb">HID 直连</button></div>
      <div id="raw"></div><div id="mapArea" hidden>
        <p>按“识别”后只移动该轴，或直接指定通道。向右横滚、向前低头、向右偏航、加油门时读数应增大，方向相反就勾选反向。</p>
        <table id="mapping"><thead><tr><th>动作</th><th>通道</th><th>识别</th><th>反向</th><th>映射输出</th></tr></thead><tbody></tbody></table>
        <div class="row"><label for="switch">ARM</label><select id="switch"></select>
        <label><input id="inverse" type="checkbox">开关反向</label><span id="armLevel"></span></div>
        ${control('dead','三轴中心死区 · %',2.5,0,20,.5)}
        <div class="row"><button id="center">① 记录中位</button><button id="range" disabled>② 结束全行程</button><button id="clearMap">重置映射</button></div>
      </div>
      <p id="message"></p>
      <div class="row end"><button id="keyboard">用键盘飞</button><button id="usePad" class="primary" disabled>保存并使用</button></div>`,true);
    let map=L.newMap(),learn=null,cal=null,configured='',prev=0,source='',calibrated=false,stamp='';
    const saySetup=s=>txt('message',s);
    const setMap=(m,ready)=>{
      map=m;cal=null;learn=null;calibrated=ready;
      $('range').disabled=true;
      for(let i=0;i<4;i++) {
        $('axis'+i).value=String(map.axes[i]);$('reverse'+i).checked=map.reverse[i];
      }
      $('switch').value=map.arm;$('inverse').checked=map.armReverse;
      $('dead').value=$('deadSlider').value=map.dead*100;fill($('deadSlider'));
    };
    const refresh=prefer=>{
      const box=$('device');box.replaceChildren();
      for(const g of r.pads()) box.add(new Option('系统手柄 '+(g.index+1)+' · '+g.id.slice(0,58),'gp'+g.index));
      if(r.hid?.opened) box.add(new Option('WebHID · EdgeTX Classic','hid'));
      if(!box.length) box.add(new Option('未检测到设备',''));
      if([...box.options].some(o=>o.value===prefer)) box.value=prefer;
      stamp='';configured='';cal=null;learn=null;
      saySetup(box.value?'等待有效输入…':'按一下遥控器按钮或移动摇杆，再点刷新。可在 Windows 运行 joy.cpl 检查。');
    };
    function setup(raw) {
      const tbody=$('mapping').querySelector('tbody');tbody.replaceChildren();
      const options=raw.axes.map((_,i)=>'<option value="'+i+'">轴 '+(i+1)+'</option>').join('');
      for(let i=0;i<4;i++) {
        const tr=document.createElement('tr');
        tr.innerHTML='<td>'+names[i]+'</td><td><select id="axis'+i+'" aria-label="'+names[i]+'通道">'+options+'</select></td>'+
          '<td><button id="learn'+i+'">识别</button></td><td><input id="reverse'+i+'" type="checkbox" aria-label="'+names[i]+'反向"></td>'+
          '<td><meter id="bar'+i+'" min="'+(i===3?0:-1)+'" max="1"></meter><span class="number" id="val'+i+'"></span></td>';
        tbody.append(tr);
        $('axis'+i).onchange=()=>{
          map.axes[i]=+$('axis'+i).value;
          map.lo[i]=-1;map.hi[i]=1;map.center[i]=0;
          calibrated=false;cal=learn=null;$('range').disabled=true;saySetup('轴已更改，请重新校准四个通道。');
        };
        $('reverse'+i).onchange=()=>{map.reverse[i]=$('reverse'+i).checked;};
        $('learn'+i).onclick=()=>{
          const current=r.read(source,performance.now());
          if(!current) return;
          learn={i,base:new L.Calibration(current),time:performance.now()};
          saySetup('只移动“'+names[i]+'”对应的摇杆到一端。');
        };
      }
      const sw=$('switch');sw.replaceChildren(new Option('空格键','key'));
      raw.axes.forEach((_,i)=>sw.add(new Option('轴 '+(i+1),'a'+i)));
      raw.buttons.forEach((_,i)=>sw.add(new Option('按钮 '+(i+1),'b'+i)));
      sw.onchange=()=>map.arm=sw.value;
      $('inverse').onchange=()=>map.armReverse=$('inverse').checked;
      pair('dead',v=>{map.dead=v/100;});
      const saved=load('map-'+stamp,null,v=>L.checked(v,raw));
      setMap(saved||L.newMap(),!!saved);
      saySetup(saved?'已载入相同通道数的校准，请核对各轴和 ARM 方向。':'确认通道后，三轴回中、油门最低，点“记录中位”。');
    }
    $('clearMap').onclick=()=>{setMap(L.newMap(),false);saySetup('已重置，请重新校准。');};
    $('center').onclick=()=>{
      const raw=r.read(source,performance.now());if(!raw) return;
      if(new Set(map.axes).size<4) return saySetup('四个动作不能共用轴。');
      learn=null;cal=new L.Calibration(raw);calibrated=false;$('range').disabled=false;
      saySetup('请把四轴分别推到两端，再回中，油门拉到底，点“结束全行程”。');
    };
    $('range').onclick=()=>{
      if(!cal) return;
      try{
        const raw=r.read(source,performance.now());cal.update(raw);
        setMap(cal.finish(map,raw),true);
        saySetup('校准完成。检查方向，油门拉到底、ARM 关，点“保存并使用”。');
      }catch(e){saySetup(e.message);}
    };
    $('scan').onclick=()=>refresh($('device').value);
    $('device').onchange=()=>refresh($('device').value);
    $('usb').onclick=async()=>{
      try {
        txt('modalError','');
        if(await r.connect())refresh('hid');
      }catch(e){error(e);}
    };
    function use(device) {
      r.clearKeys();S.lock.reset();
      if(device!=='hid')r.disconnect();
      if(device==='keys') {
        r.source='keys';r.bound=null;r.map=L.newMap();
        txt('inputMode','键盘 · 美手');txt('radioName','连接遥控器');
      } else {
        const raw=r.read(device,performance.now());
        if(!raw || !calibrated || device!==configured) return saySetup('请先完成有效轴的校准。');
        try {
          const m=L.checked(map,raw);
          const signal=L.decode(m,raw);
          if(!signal || signal.rc[3]>.05 || signal.arm===true) return saySetup('请把油门降到 5% 以下并关闭 ARM。');
          r.map=m;r.source=device;
          r.bound=r.pads().find(g=>'gp'+g.index===device)?.id??null;
          save('map-'+stamp,m);
          txt('inputMode',device==='hid'?'EdgeTX Classic':'系统手柄');
          txt('radioName',device==='hid'?'HID 已选':'手柄已选');
        }catch(e){return error(e);}
      }
      $('radio').classList.toggle('bound',device!=='keys');
      close();reset();say(device==='keys'?'键盘已启用':'映射已应用 · 低油门，ARM 先关后开');
    }
    $('keyboard').onclick=()=>use('keys');
    $('usePad').onclick=()=>use($('device').value);
    refresh(r.source);
    S.refreshModal=now=>{
      if(now-prev<24)return;prev=now;
      source=$('device').value;
      const raw=source?r.read(source,performance.now()):null;
      if(!raw) {
        if(configured) {saySetup('输入失联，请检查设备并刷新。');configured='';cal=null;learn=null;}
        $('mapArea').hidden=true;$('usePad').disabled=true;
        txt('raw',source==='hid'&&r.bad?'未识别的 HID 格式，请使用 Classic 模式或系统手柄。':'');
        return;
      }
      const current=(source==='hid'?'hid':'pad')+'-'+raw.axes.length+'-'+raw.buttons.length;
      if(configured!==source || stamp!==current) {
        configured=source;stamp=current;setup(raw);
      }
      $('mapArea').hidden=false;
      if(learn) {
        const idx=learn.base.detect(raw);
        if(idx!==null) {
          const i=learn.i;$('axis'+i).value=idx;$('axis'+i).onchange();
          saySetup(names[i]+' 已识别为轴 '+(idx+1)+'。检查是否有重复，再记录中位。');
        } else if(performance.now()-learn.time>8000) {saySetup('未识别到单独移动的轴，请重试。');learn=null;}
      }
      if(cal) cal.update(raw);
      $('raw').innerHTML=raw.axes.map((v,i)=>'<span'+(Math.abs(v)>.35?' class="lit"':'')+'>'+(i+1)+' '+num(v,2)+'</span>').join('')+
        raw.buttons.map((v,i)=>v?'<span class="lit">B'+(1+i)+'</span>':'').join('');
      const sample=L.decode(map,raw);
      const ok=sample && calibrated && !learn && !cal;
      $('usePad').disabled=!ok;
      if(!sample) return;
      txt('armLevel',sample.arm===null?'空格':sample.arm?'ON':'OFF');
      for(let i=0;i<4;i++) {
        $('bar'+i).value=sample.rc[i];
        txt('val'+i,num(sample.rc[i]*100,0)+'%');
      }
    };
  };
  layout();requestAnimationFrame(tick);
})();
