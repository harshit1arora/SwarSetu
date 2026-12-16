/* Local Chrome benchmark. Synthetic 16 kHz signal plus controlled recognition;
   real desk worklet, real Saathi panel and local authenticated /turn. */
const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs');
const url=process.env.JUDGE_ORIGIN;
assert.equal(new URL(url).hostname,'127.0.0.1');
const questions={
 en:'What is my available balance?',hi:'मेरे खाते में कितना बैलेंस है?',mix:'Mera balance kitna hai?',
 mr:'माझी शिल्लक किती आहे?',gu:'મારું બેલેન્સ કેટલું છે?',ta:'என் கணக்கில் இருப்பு எவ்வளவு?',
 te:'నా ఖాతాలో బ్యాలెన్స్ ఎంత?',kn:'ನನ್ನ ಖಾತೆಯ ಬ್ಯಾಲೆನ್ಸ್ ಎಷ್ಟು?',ml:'എന്റെ ബാലൻസ് എത്രയാണ്?',
 bn:'আমার ব্যালেন্স কত?',as:'মোৰ বেলেঞ্চ কিমান?',pa:'ਮੇਰਾ ਬੈਲੇਂਸ ਕਿੰਨਾ ਹੈ?',or:'ମୋ ବାଲାନ୍ସ କେତେ?'
};
(async()=>{
 const b=await chromium.launch({channel:'chrome',args:['--disable-gpu','--autoplay-policy=no-user-gesture-required']});
 try{
 const p=await b.newPage({viewport:{width:390,height:844}});
 const login=await p.request.post(url+'/api/sample/login',{data:{slot:1},headers:{Origin:url}});
 assert.ok(login.ok());
 await p.goto(url,{waitUntil:'domcontentloaded'});
 await p.locator('#saathi #launch').click();
 await p.addScriptTag({url:'/local-hindi-mic.js'});
 await p.evaluate(()=>{
   const real=window.fetch.bind(window);
   window.postTest=async(name,data)=>{
     const r=await real('/api/'+name,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
     if(!r.ok)throw Error(name+' '+r.status);return r.json();
   };
   window.fetch=async(u,...args)=>{
     if(u==='/api/saathi/listen'||String(u).startsWith('/api/voice/recognize')){
       const guide=u==='/api/saathi/listen';
       await new Promise(r=>setTimeout(r,400));
       return Response.json({language:window.lang,text:guide?'EMI':window.q,confidence:.96});
     }
     return real(u,...args);
   };
   navigator.mediaDevices.getUserMedia=async()=>{
     const ctx=new AudioContext({sampleRate:16000}),dst=ctx.createMediaStreamDestination();
     await ctx.resume();
     const osc=ctx.createOscillator();osc.connect(dst);osc.start(ctx.currentTime+.25);osc.stop(ctx.currentTime+1.53);
     window.audioEnd=performance.now()+1530;
     dst.stream.getTracks()[0].addEventListener('ended',()=>ctx.close());
     window.cleanupAudio=()=>ctx.close().catch(()=>{});
     return dst.stream;
   };
 });
 const rows=[];
 for(const [lang,q] of Object.entries(questions)){
 const row=await p.evaluate(async({lang,q})=>{
   window.lang=lang;window.q=q;
   const picker=document.querySelector('#site-language'),root=document.querySelector('#saathi').shadowRoot;
   picker.value=lang;picker.dispatchEvent(new Event('change'));
   const start=await postTest('start',{lang,auto:false});
   root.querySelector('#reset').click();
   root.querySelector('#mic').click();
   const wait=async fn=>{const at=performance.now();while(!fn()){if(performance.now()-at>12000)throw Error('timeout '+lang);await new Promise(r=>setTimeout(r,8))}};
   await wait(()=>root.querySelector('.reply a'));
   const saathi=Math.round(performance.now()-audioEnd);await cleanupAudio();
   const timings=[];
   for(let j=0;j<11;j++){
     root.querySelector('#reset').click();
     const input=root.querySelector('input');input.value='EMI';
     const now=performance.now();root.querySelector('form').requestSubmit();
     timings.push(performance.now()-now);
   }
   const textMs=+timings.sort((a,b)=>a-b)[5].toFixed(2);
   let heard=false;
   await new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>reject(Error('desk timeout')),12000);
      LocalHindiMic.listen(t=>{heard=t;clearTimeout(timer);resolve()},e=>reject(Error(e)),()=>{},lang,()=>{},null,true,false);
   });
   const captured=Math.round(performance.now()-audioEnd);
   if(heard!==q)throw Error('recognition');
   const result=await postTest('turn',{call:start.call,text:heard,lang,confidence:.96});
   const desk=Math.round(performance.now()-audioEnd);
   await cleanupAudio();await postTest('end',{call:start.call});
   return {lang,saathi,textMs,captured,desk,intent:result.intent,replyLang:result.lang};
 },{lang,q});
 rows.push(row);console.log(JSON.stringify(row));
 if(process.env.REPORT)fs.writeFileSync(process.env.REPORT,JSON.stringify(rows,null,2));
 }
 }finally{await b.close()}
})();
