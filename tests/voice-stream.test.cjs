/* Run with node --test tests/voice-stream.test.cjs. No cloud or mic required. */
const test=require('node:test'),assert=require('node:assert/strict');
const vm=require('node:vm'),fs=require('node:fs');
const code=name=>fs.readFileSync(__dirname+'/../frontend/js/'+name+'.js','utf8');

test('Azure joins segments across a pause, discards aborted speech',()=>{
  let recognizer,clock=0,finals=[],drafts=[];
  const timers=new Map();
  const env={
    SpeechSDK:{
      SpeechConfig:{fromAuthorizationToken:()=>({setProperty(){}})},OutputFormat:{},
      AudioConfig:{fromDefaultMicrophoneInput(){}},ResultReason:{RecognizedSpeech:1},
      SpeechRecognizer:class{
        constructor(){recognizer=this}
        close(){}
        startContinuousRecognitionAsync(){}
        stopContinuousRecognitionAsync(done){done()}
      }
    },
    setTimeout(cb){timers.set(++clock,cb);return clock},clearTimeout(id){timers.delete(id)}
  };
  const cloud=vm.runInNewContext(code('cloud-voice')+'\nCloudVoice',env);
  const start=()=>cloud.listen({},'hi-IN',t=>drafts.push(t),t=>finals.push(t),assert.fail,()=>{});
  const speak=text=>recognizer.recognized(null,{result:{reason:1,text}});
  start();speak('मेरी EMI');recognizer.recognizing(null,{result:{text:'कब'}});
  assert.equal(timers.size,1);assert.equal(drafts.at(-1),'मेरी EMI कब');
  speak('कब है');assert.equal(finals.length,0);timers.get(clock)();
  assert.deepEqual(finals,['मेरी EMI कब है']);
  const second=start();speak('stop');second.abort();assert.equal(timers.size,0);
});
test('Groq emits rolling previews but sends one complete turn after silence',()=>{
  let Capture;
  const events=[];
  vm.runInNewContext(code('hindi-capture'),{
    sampleRate:16000,AudioWorkletProcessor:class{port={postMessage:e=>events.push(e)}},
    registerProcessor:(name,c)=>Capture=c
  });
  const c=new Capture({processorOptions:{preview:true,limit:30}});
  const frames=(n,v)=>{for(let i=0;i<n;i++)if(!c.process([[new Float32Array(128).fill(v)]]))break};
  frames(300,.12);frames(125,0);frames(100,.11);
  assert.equal(events.filter(e=>e.preview).length,2); // Initial phrase and resumed speech
  assert.equal(events.filter(e=>e.pcm).length,0);
  frames(200,0);assert.equal(events.filter(e=>e.pcm).length,1);
  assert(events.at(-1).pcm.length>0);assert(events.at(-1).quietMs>=1500);
});
test('sustained speech interrupts playback, a brief spike does not, tracks released',async()=>{
  let tick,level=0,interruptions=0,stops=0;
  const env={
    navigator:{mediaDevices:{getUserMedia:async()=>({getTracks:()=>[{stop(){stops++}}]})}},
    performance:{now:()=>0},requestAnimationFrame:f=>{tick=f},cancelAnimationFrame(){},
    AudioContext:class{
      createAnalyser(){return {getFloatTimeDomainData:s=>s.fill(level)}}
      createMediaStreamSource(){return {connect(){}}}
      async close(){}
    }
  };
  const mic=vm.runInNewContext(code('local-hindi-mic')+'\nLocalHindiMic',env);
  const monitor=mic.monitor(()=>{interruptions++;monitor.abort()});
  await new Promise(setImmediate);
  tick(100);level=.15;tick(300);level=0;tick(400);
  assert.equal(interruptions,0);level=.15;tick(500);tick(690);
  assert.equal(interruptions,1);assert.equal(stops,1);
});

test('playback hands the existing stream to recognition without reopening the mic',async()=>{
  let opens=0,stops=0,loads=0,port;
  const env={AbortController,setTimeout,clearTimeout,performance:{now:()=>0},
    requestAnimationFrame(){},cancelAnimationFrame(){},
    navigator:{mediaDevices:{getUserMedia:async()=>{
      opens++;return {active:true,getTracks:()=>[{stop(){stops++}}]};
    }}},
    AudioContext:class{
      state='running';audioWorklet={addModule:async()=>{loads++}};
      createAnalyser(){return {}}
      createMediaStreamSource(){return {connect(){},disconnect(){}}}
      async close(){}
    },
    AudioWorkletNode:class{constructor(){this.port=port={}}connect(){}disconnect(){}}
  };
  const mic=vm.runInNewContext(code('local-hindi-mic')+'\nLocalHindiMic',env);
  const monitor=mic.monitor(()=>{});
  await new Promise(setImmediate);
  monitor.handoff();
  const listener=mic.listen(()=>{},assert.fail,()=>{},'hi');
  await new Promise(setImmediate);
  assert.equal(typeof port.onmessage,'function');
  assert.equal(opens,1);assert.equal(loads,1);assert.equal(stops,0);
  listener.abort();assert.equal(stops,1);
});
