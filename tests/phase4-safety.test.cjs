const test=require('node:test'), assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const src=name=>fs.readFileSync(__dirname+'/../frontend/js/'+name+'.js','utf8');
const mic=vm.runInNewContext(src('local-hindi-mic')+'\nLocalHindiMic');
test('only finished questions and confident confirmations shorten silence',()=>{
 for(const q of ['What is my balance?', 'मेरी EMI कब है?', 'Mera balance kitna hai', 'মোৰ বেলেঞ্চ কিমান?', 'என் இருப்பு எவ்வளவு?']){
  assert.equal(mic.endpoint(q,.95),'fast',q);
  assert.equal(mic.finalDelay(q,.25,1500),1500);
 }
 for(const q of ['How much is my balance if','Which card, actually what is my balance?', 'what is my balance 1234?', 'मेरे कार्ड का बैलेंस कितना है?', 'my EMI is','please block it','change the other one','wait, when is my EMI due?']){
  assert.equal(mic.endpoint(q,.99),null,q);
  assert.equal(mic.finalDelay(q,.99,950),950);
 }
 assert.equal(mic.finalDelay('हाँ',.98,1500),150);
 assert.equal(mic.finalDelay('yes',.3,1500),1500);
});
test('replay reuses only the matching in-memory buffer, changing speed or replacing a reply refetches',async()=>{
 const app=src('app');
 let calls=0,plays=0;
 const ctx={
  generation:1, call:'local',lastReply:{code:'hi'},prepareAudio(){},AbortController,
  CloudVoice:{ready:async()=>({sarvam:true})},
  fetch:async()=>{calls++;return {ok:true,arrayBuffer:async()=>new ArrayBuffer(10)}},
  context:{state:'running',decodeAudioData:async()=>({}),createBufferSource:()=>({connect(){},start(){plays++}}),
    createAnalyser:()=>({connect(){},getFloatTimeDomainData(){}})},
  requestAnimationFrame(){},showMicLevel(){},speech:null
 };
 const play=vm.runInNewContext(app.slice(app.indexOf('  function firstSentence'),app.indexOf('  function completeAudio'))+'\nlocalPlayback',ctx);
 const say=(rate=1.25)=>play('नमस्ते','hi-IN',rate,1,'hi',()=>{});
 await say();await say();assert.equal(calls,1);
 await say(.91);assert.equal(calls,2);
 ctx.lastReply={code:'hi'};await say(.91);assert.equal(calls,3);
 assert.equal(plays,4);
});

test('partial EMI phrases survive punctuation and pauses, then yield a single complete turn',()=>{
 for(const q of ['मेरी next EMI.', 'मेरी अगली ईएमआई।','When is my next…'.slice(0,-1)]){
   assert.equal(mic.endpoint(q,.99),'unfinished');
 }
 for(const q of ['मेरी अगली ईएमआई कब है?', 'Meri next EMI kab due hai?', 'नहीं, धन्यवाद।','No, thank you so much.']){
   assert.equal(mic.endpoint(q,.99),'fast',q);
 }
 let Capture;
 const events=[];
 vm.runInNewContext(src('hindi-capture'),{sampleRate:16000,
   AudioWorkletProcessor:class{port={postMessage:e=>events.push(e)}},
   registerProcessor:(name,c)=>Capture=c});
 const c=new Capture({processorOptions:{speculate:true}});
 function frames(n,x){for(let i=0;i<n;i++)if(!c.process([[new Float32Array(128).fill(x)]]))break}
 frames(90,.2);frames(35,0);
 c.port.onmessage({data:{unfinished:1}});
 frames(180,0);
 assert.equal(events.filter(e=>e.pcm).length,0);
 frames(80,.2);frames(35,0);
 assert.ok(events.some(e=>e.resumed));
 c.port.onmessage({data:{fast:2}});
 frames(75,0);
 assert.equal(events.filter(e=>e.pcm).length,1);
});
test('corrections wait and interruptions preserve the microphone',()=>{
 for(const q of ['My credit card, actually…','Mera card, sorry','मेरी ईएमआई और'])
  assert.equal(mic.endpoint(q,.95),'unfinished',q);
 const app=src('app'), start=app.indexOf('  function interrupt()'),events=[];
 const ctx={delivery:v=>events.push(v),closing:false,call:'local',phase:'speaking',
  interruptMonitor:{handoff:()=>events.push('handoff')},
  stopAudio:()=>{assert.equal(ctx.interruptMonitor,null);events.push('stop')},
  scheduleListening:delay=>events.push(delay)};
 const interrupt=vm.runInNewContext(app.slice(start,app.indexOf('  const wave=el(',start))+'\ninterrupt',ctx);
 interrupt();
 ctx.closing=true;
 interrupt();
 assert.deepEqual(events,[true,'handoff','stop',0]);
});
test('Chrome fallback respects explicit ASR quota, pause and speech timing',async()=>{
 const app=src('app'), start=app.indexOf('  async function listen(test)');
 const listen=app.slice(start,app.indexOf("  el('end').onclick=",start));
 const nodes={},turns=[];
 const ctx={select:{value:'hi'},saving:{checked:false},micEpoch:0,call:'local',recognition:null,phase:'ready',busy:false,el:id=>nodes[id]??={},
  setPhase(){},CloudVoice:{ready:async()=>({sarvam:true,sarvamAsr:false})},LocalHindiMic:mic,
  Recognition:class{start(){}},locale:()=> 'hi-IN',current:()=> 'hi',performance:{now:()=>123},
  scheduleListening(){},turn:(...args)=>turns.push(args),clearTimeout,setTimeout,cloudPauseUntil:0};
 await vm.runInNewContext(listen+';listen(false)',ctx);
 const r=ctx.recognition;
 assert.equal(r.lang,'hi-IN');
 assert.equal(mic.finalDelay('मेरी नेक्स्ट एमी',.95,1500),2100);
 assert.equal(mic.finalDelay('मेरी नेक्स्ट एमी कब है',.95,1500),350);
 r.onspeechstart();r.onspeechend();
 r.onresult({resultIndex:0,results:[{isFinal:true,0:{transcript:'मेरी नेक्स्ट एमी कब है',confidence:.95}}]});
 r.onend();
 assert.deepEqual(turns,[['मेरी नेक्स्ट एमी कब है',.95,123]]);
});

test('regional recognition keeps native and Latin speech and rejects unrelated scripts',()=>{
 for(const [lang,value] of Object.entries({hi:'कितने पैसे',mr:'माझे खाते',gu:'મારું ખાતું',ml:'എന്റെ പണം',as:'মোৰ টকা',bn:'আমার টাকা',te:'నా ఖాతా',ta:'என் பணம்',kn:'ನನ್ನ ಹಣ',pa:'ਮੇਰੇ ਪੈਸੇ',or:'ମୋ ଖାତା',mix:'मेरी next EMI',en:'my balance'})){
   assert.equal(mic.transcript(value,lang),value.normalize('NFC'));
   assert.equal(mic.transcript('  EMI  1234 ',lang),'EMI 1234');
   if(lang!=='en')assert.equal(mic.transcript('もれかんと',lang),'');
 }
 assert.equal(mic.transcript('ഹലോ, ഹലോ, ഹലോ, ഹലോ, ഹലോ, ഹലോ','ml'),'');
 assert.equal(mic.transcript('હહહહહહહહ','gu'),'');
 assert.equal(mic.transcript('हां हां','hi'),'हां हां');
 assert.equal(mic.transcript('میرے کھاتے', 'hi'),'');
 assert.equal(mic.transcript('εν்து வாளின்','ml'),'');
});
