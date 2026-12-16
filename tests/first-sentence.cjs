// The first sentence of a reply starts playing before the rest of the reply's audio has arrived.
// Run against a disposable local stand-in desk with sample login: JUDGE_ORIGIN=http://127.0.0.1:8837 node tests/first-sentence.cjs
const {chromium}=require('playwright'),assert=require('node:assert/strict');
(async()=>{
const base=process.env.JUDGE_ORIGIN||'http://127.0.0.1:8837';
assert.equal(new URL(base).hostname,'127.0.0.1');
const browser=await chromium.launch({channel:process.env.BROWSER_CHANNEL||'chrome'});
try{
  const p=await browser.newPage({viewport:{width:390,height:844}});
  p.setDefaultTimeout(8000);
  p.on('pageerror',e=>console.error(e.message));
  await p.addInitScript(()=>{
    window.events=[];
    const start=AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start=function(...a){window.events.push(['play',performance.now(),this.buffer.duration]);return start.apply(this,a);};
    window.SpeechRecognition=class{start(){window.mic=this}stop(){}abort(){}};
  });
  // 0.4 s of tone per request; the second request (the rest of the reply) answers 1.5 s late.
  const rate=16000,n=rate*0.4,wav=Buffer.alloc(44+n*2);
  wav.write('RIFF',0);wav.writeUInt32LE(36+n*2,4);wav.write('WAVEfmt ',8);wav.writeUInt32LE(16,16);wav.writeUInt16LE(1,20);
  wav.writeUInt16LE(1,22);wav.writeUInt32LE(rate,24);wav.writeUInt32LE(rate*2,28);wav.writeUInt16LE(2,32);wav.writeUInt16LE(16,34);
  wav.write('data',36);wav.writeUInt32LE(n*2,40);
  for(let i=0;i<n;i++)wav.writeInt16LE(Math.round(8000*Math.sin(i/8)),44+i*2);
  const texts=[];
  await p.route('**/api/cloud-speech',r=>r.fulfill({json:{enabled:false,localHindi:false,groqSpeech:false}}));
  await p.route('**/api/speech',async r=>{
    const {text}=JSON.parse(r.request().postData());texts.push(text);
    if(texts.length===2)await new Promise(ok=>setTimeout(ok,1500));
    await p.evaluate(t=>window.events.push(['audio',performance.now(),t]),text).catch(()=>{});
    await r.fulfill({status:200,headers:{'Content-Type':'audio/wav'},body:wav});
  });
  assert.equal((await p.request.post(base+'/api/sample/login',{data:{slot:1},headers:{Origin:base}})).status(),200);
  await p.goto(base+'/desk');
  await p.selectOption('#lang','en');
  await p.click('#start');
  await p.waitForFunction(()=>window.events.filter(e=>e[0]==='play').length>=2,null,{timeout:10000});
  const events=await p.evaluate(()=>window.events);
  const plays=events.filter(e=>e[0]==='play'),audio=events.filter(e=>e[0]==='audio');
  assert.equal(texts.length,2,JSON.stringify(texts));
  assert.match(texts[0],/[.!?।]$/);                         // the first request is one sentence
  assert.ok(plays[0][1]<audio[1][1],'first sentence played before the rest arrived');
  assert.ok(plays[1][1]>=audio[1][1],'the rest played after it arrived');
  console.log(`PASS first sentence playing ${Math.round(audio[1][1]-plays[0][1])} ms before the rest's audio arrived:`,JSON.stringify(texts));
}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
