// Run with node tests/mic-routing.cjs. No live microphone or provider credits required.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const source = name => fs.readFileSync(__dirname+'/../frontend/js/'+name+'.js','utf8');
const desk = source('app');
const listen = desk.slice(desk.indexOf('  async function listen(test)'),desk.indexOf("  el('end').onclick="));
async function check(lang,sarvamAsr){
  const nodes = {};
  let request;
  const context={
    select:{value:lang}, current:()=>lang, recognition:null, phase:'ready', busy:false, call:'test',
    micEpoch:0, el:id=>nodes[id]??={}, cloudPauseUntil:0, showMicLevel(){},
    setPhase(){}, CloudVoice:{ready:async()=>({sarvamAsr,groqSpeech:true})},
    LocalHindiMic:{listen(...args){request=args;return {}}}
  };
  await vm.runInNewContext(listen+';listen(false)',context);
  assert.equal(request[3],lang);
  request[5]('नमस्ते');
  assert.equal(nodes['live-draft'].textContent,'नमस्ते');
  request[5]('PIN 1234');
  assert.equal(nodes['live-draft'].textContent,'•••');
  context.micEpoch++;
  request[5]('late');
  assert.equal(nodes['live-draft'].textContent,'•••');
}
(async()=>{
  for(const code of 'en hi mix gu mr ta te kn ml bn pa as or'.split(' ')){
    await check(code,true);await check(code,false);
  }
  let Capture;
  const events=[];
  vm.runInNewContext(source('hindi-capture'),{
    sampleRate:16000,registerProcessor:(_,c)=>Capture=c,
    AudioWorkletProcessor:class {constructor(){this.port={postMessage:e=>events.push(e)}}}
  });
  const mic=new Capture({processorOptions:{preview:true,speculate:true,limit:30}});
  const play=(n,v)=>{for(let i=0;i<n;i++)if(!mic.process([[new Float32Array(128).fill(v)]]))break;};
  play(155,.05);play(90,0);
  assert(events.some(x=>x.preview));assert(events.some(x=>x.snapshot));
  assert(!events.some(x=>x.pcm));
  play(80,.05);assert(events.some(x=>x.resumed));
  play(200,0);assert.equal(events.filter(x=>x.pcm?.length).length,1);
  console.log('13 languages x 2 routes, masked live preview, pause, resume and single final passed');
})().catch(e=>{console.error(e);process.exitCode=1});
