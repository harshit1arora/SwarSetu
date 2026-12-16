/* Run on local stand-in data only. Uses live provider credits. Inputs are public synthetic questions. */
const {chromium}=require('playwright'),fs=require('node:fs'),assert=require('node:assert/strict');
const url=process.env.JUDGE_ORIGIN;
assert.equal(new URL(url).hostname,'127.0.0.1');
(async()=>{
 const b=await chromium.launch({channel:'chrome',args:['--disable-gpu','--autoplay-policy=no-user-gesture-required']});
 try{
 const c=await b.newContext();
 const login=await c.request.post(url+'/api/sample/login',{data:{slot:3},headers:{Origin:url}});
 assert.ok(login.ok());
 const rows=[];
 for(const lang of process.argv.slice(2)){
 const p=await c.newPage();
 try{
 const audio=fs.readFileSync(process.env.CLIPS+'/p5-'+lang+'.wav').toString('base64');
 await p.addInitScript(({lang,audio})=>{
   localStorage.setItem('swarsetu-call-language',lang);
   window.runInfo={lang};const out=window.runInfo;
   let sent=false;
   const streams=new Map();
   navigator.mediaDevices.getUserMedia=async()=>{
     const ctx=new AudioContext({sampleRate:16000});
     await ctx.resume();
     const sink=ctx.createMediaStreamDestination();
     streams.set(sink.stream,{ctx,sink});return sink.stream;
   };
   const connect=MediaStreamAudioSourceNode.prototype.connect;
   MediaStreamAudioSourceNode.prototype.connect=function(dest,...args){
     const result=connect.call(this,dest,...args);
     if(!sent&&dest instanceof AudioWorkletNode){
       sent=true;
       const {ctx,sink}=streams.get(this.mediaStream);
       ctx.decodeAudioData(Uint8Array.from(atob(audio),ch=>ch.charCodeAt(0)).buffer).then(buffer=>{
         const src=ctx.createBufferSource();src.buffer=buffer;src.connect(sink);
         const samples=buffer.getChannelData(0);
         let i=samples.length-1;while(i>0&&Math.abs(samples[i])<.012)i--;
         out.end=performance.now()+250+i*1000/buffer.sampleRate;
         src.start(ctx.currentTime+.25);
       });
     }
     return result;
   };
   // Observe the first non-silent frame of the real output graph, not the fetch or play command.
   const start=AudioBufferSourceNode.prototype.start;
   AudioBufferSourceNode.prototype.start=function(...args){
     if(out.reply&&this.context.sampleRate!==16000){
       const ctx=this.context,probe=ctx.createScriptProcessor(512,1,1);
       this.connect(probe);probe.connect(ctx.destination);
       probe.onaudioprocess=e=>{
         if(out.ms)return;
         const a=e.inputBuffer.getChannelData(0);
         const i=a.findIndex(x=>Math.abs(x)>.01);
         if(i===-1)return;
         const stamp=ctx.getOutputTimestamp();
         const at=e.playbackTime+(i-1024)/ctx.sampleRate;
         out.ms=Math.round((stamp.performanceTime>0?stamp.performanceTime+(at-stamp.contextTime)*1000:performance.now())-out.end);
         probe.disconnect();
       };
     }
     return start.apply(this,args);
   };
   const real=fetch;
   window.fetch=async(u,args)=>{
      const res=await real(u,args);
      if(u==='/api/turn'){
        const data=await res.clone().json();
        out.reply=data.text;out.intent=data.intent;out.heard=JSON.parse(args.body).text;
        out.toText=Math.round(performance.now()-out.end);
      }
      if(out.reply&&(/voice\/speak|api\/speech/.test(u)))out.provider=[u,res.status];
      if(res.status>=400)out.error=[u,res.status];
      return res;
   };
 },{lang,audio});
 await p.goto(url+'/desk',{waitUntil:'domcontentloaded'});
 await p.locator('#start').click();
 await p.waitForFunction(()=>window.runInfo.ms,{},{timeout:24500}).catch(()=>{});
 const row=await p.evaluate(()=>window.runInfo);
 console.log(JSON.stringify(row));rows.push(row);
 if(!row.ms || row.intent!=='clarify')process.exitCode=1;
 await p.evaluate(()=>document.querySelector('#end').click());
 await p.waitForTimeout(200);
 if(process.env.REPORT)fs.writeFileSync(process.env.REPORT,JSON.stringify(rows,null,2));
 }finally{await p.close()}
 }
 }finally{await b.close()}
})();
