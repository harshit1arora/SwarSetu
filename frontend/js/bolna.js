// One transport at a time. Banking state always belongs to the signed-in desk.
window.DeskAudio = (() => {
  const el=id=>document.getElementById(id);
  let active,stream,ctx,frame,epoch=0,remote=0,muted=false;
  const supported=()=>['en','hi','mix'].includes(el('lang').value);
  const bars=id=>Array.from({length:32},()=>el(id).appendChild(document.createElement('i')));
  const mic=bars('mic-level'), agent=bars('agent-level');
  function draw(nodes,level){
    nodes.forEach((node,i)=>{
      const v=typeof level==='number'?level*(.55+.45*Math.sin(i*2+performance.now()/95)):level[i];
      node.style.transform='scaleY('+Math.max(.08,Math.min(1,v))+')';
    });
  }
  function route(){
    el('bolna-box').hidden=!supported()||!window.BolnaWebCall||!el('end').disabled;
    el('voice-route').textContent=supported() && window.BolnaWebCall ?
      'Bolna · Simran · Audio may be recorded. Never say a PIN or OTP.' :
      'Browser voice · '+el('lang').selectedOptions[0].textContent;
  }
  function stop(){
    epoch++;
    cancelAnimationFrame(frame);
    stream?.getTracks().forEach(t=>t.stop());stream=null;
    ctx?.close().catch(()=>{});ctx=null;
    const old=active;active=null;old?.stop().catch(()=>{});
    el('live-call').hidden=true;
    el('bolna-mute').hidden=true;
    muted=false;remote=0;
  }
  async function meter(id){
    if(!navigator.mediaDevices?.getUserMedia)return;
    const input=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true}});
    if(epoch!==id){input.getTracks().forEach(t=>t.stop());return;}
    stream=input;
    ctx=new AudioContext();
    await ctx.resume();
    if(epoch!==id)return;
    const analyzer=ctx.createAnalyser();
    analyzer.fftSize=512;
    ctx.createMediaStreamSource(stream).connect(analyzer);
    const samples=new Float32Array(512);
    let last=0;
    function tick(now){
      if(epoch!==id)return;
      if(now-last>36){
        analyzer.getFloatTimeDomainData(samples);
        const levels=mic.map((_,i)=>{
          let sum=0;
          for(let j=16*i;j<16*i+16;j++)sum+=samples[j]*samples[j];
          return muted?0:Math.sqrt(sum/16)*10;
        });
        draw(mic,levels);draw(agent,remote);last=now;
      }
      frame=requestAnimationFrame(tick);
    }
    tick(0);
  }
  function begin(bridged){
    stop();
    el('live-call').hidden=false;
    if(bridged)meter(epoch).catch(()=>{el('mic-level').title='Microphone meter unavailable';});
  }
  async function connect(cid,phase,ended){
    const id=epoch;
    const call=active=new BolnaWebCall({getSession:()=>api('voice/web-session',{call:cid})});
    const on=(name,fn)=>call.on(name,data=>{if(id===epoch&&call===active)fn(data);});
    on('call-start',()=>{
      phase('listen');
      el('bolna-mute').hidden=false;
      el('bolna-mute').textContent='Mute';
    });
    on('volume-level',v=>{remote=Math.min(1,v*5);phase(v>.018?'speaking':'listen');});
    on('call-end',()=>ended(false));
    on('error',()=>ended(true));
    try{await call.start();}catch{if(id===epoch)ended(true);}
  }
  el('bolna-mute').onclick=()=>{
    if(!active)return;
    muted=!muted;active.setMuted(muted);
    stream?.getAudioTracks().forEach(t=>t.enabled=!muted);
    el('bolna-mute').textContent=muted?'Unmute':'Mute';
  };
  el('lang').addEventListener('change',route);
  document.addEventListener('DOMContentLoaded',()=>api('voice/web-config',{}).then(config=>{
    if(!config.bolna)return;
    const script=document.createElement('script');
    script.src='/bolna-web-call.min.js';
    script.onload=()=>{route();};
    document.head.append(script);
  }).catch(()=>{}));
  return {stop,connect,begin,route,useBolna:()=>supported()&&!!window.BolnaWebCall,
    mic:v=>{if(!active)draw(mic,Math.min(1,v*10));},
    level:v=>{if(!active)draw(agent,Math.min(1,v));}};
})();
