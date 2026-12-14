const {chromium}=require('playwright'),assert=require('node:assert/strict');
(async()=>{
// Run against a disposable local stand-in database with sample login enabled.
const browser=await chromium.launch({channel:process.env.BROWSER_CHANNEL||'chrome'});
try{
const base=process.env.JUDGE_ORIGIN||'http://127.0.0.1:8837';
assert.equal(new URL(base).hostname,'127.0.0.1');
const p=await browser.newPage({viewport:{width:390,height:844}});
p.setDefaultTimeout(5000);
p.on('pageerror',console.error);
let ends=0;
p.on('request',r=>{if(r.url().endsWith('/api/end'))ends++});
await p.addInitScript(()=>{
Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>[],speak(u){window.u=u;u.onstart?.()},cancel(){}}});
window.SpeechRecognition=class{start(){window.m=this}stop(){window.m=null;this.onend()}abort(){window.m=null}};
});
await p.route('**/api/speech',r=>r.fulfill({status:404}));
assert.equal((await p.request.post(base+'/api/sample/login',{data:{slot:3},headers:{Origin:base}})).status(),200);
await p.goto(base+'/desk');
await p.selectOption('#lang','en');
await p.click('#start');
await p.waitForFunction(()=>window.u);
assert.doesNotMatch(await p.evaluate(()=>u.text),/rehearsal|fixture|demo/i);
await p.evaluate(()=>u.onend());
await p.waitForFunction(()=>window.m);
await p.evaluate(()=>m.onresult({resultIndex:0,results:[Object.assign([{transcript:'goodbye',confidence:1}],{isFinal:true})]}));
await p.waitForFunction(()=>/goodbye/i.test(u.text));
assert.equal(ends,0);
await p.evaluate(()=>u.onend());
await p.waitForSelector('#start');
await p.waitForTimeout(450);
assert.equal(ends,1);
assert.ok(await p.evaluate(()=>!window.m));
console.log('PASS farewell playback, one end request, microphone off');
}finally{await browser.close()}
})()
