const {chromium}=require('playwright'),assert=require('node:assert/strict');
(async()=>{
// Run against a disposable local stand-in database with sample login enabled.
const browser=await chromium.launch({channel:process.env.BROWSER_CHANNEL||'chrome'});
try{
const base=process.env.JUDGE_ORIGIN||'http://127.0.0.1:8837';
assert.equal(new URL(base).hostname,'127.0.0.1');
const p=await browser.newPage({viewport:{width:390,height:844}});
p.setDefaultTimeout(12000);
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
const speed='[aria-label="Voice speed"]';
await p.selectOption(speed,'0.91');
await p.click('#start');
await p.waitForFunction(()=>window.u);
assert.equal(await p.evaluate(()=>Number(u.rate.toFixed(2))),0.91);
async function ask(text){
  await p.evaluate(()=>u.onend());
  await p.waitForFunction(()=>window.m);
  await p.evaluate(transcript=>{
    const mic=window.m;window.u=null;
    mic.onresult({resultIndex:0,results:[Object.assign([{transcript,confidence:1}],{isFinal:true})]});
  },text);
  await p.waitForFunction(()=>window.u);
  return p.evaluate(()=>u.text);
}
assert.match(await ask('Digital balance'),/₹/);
await p.reload();
await p.getByRole('button',{name:/Resume topic/}).click();
await p.waitForFunction(()=>window.u);
assert.equal(await p.inputValue(speed),'0.91');
assert.ok(await p.locator('#log').getByText(/✓/).count());
await p.selectOption(speed,'1.25');
assert.match(await ask('recent transactions'),/₹/);
assert.equal(await p.evaluate(()=>u.rate),1.25);
await p.click('#end');
await p.waitForSelector('#start');
await p.reload();
assert.equal(await p.getByRole('button',{name:/Resume topic/}).count(),0);
console.log('PASS reload, read context, voice speed and explicit end');
}finally{await browser.close()}
})()
