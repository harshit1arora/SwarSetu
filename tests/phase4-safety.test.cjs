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
 const play=vm.runInNewContext(app.slice(app.indexOf('  async function localPlayback'),app.indexOf('  function completeAudio'))+'\nlocalPlayback',ctx);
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
