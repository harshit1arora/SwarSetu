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
const post=async(path,data)=>{
 const response=await p.request.post(base+'/api/'+path,{data,headers:{Origin:base}});
 assert.equal(response.status(),200,path);
 return response.json();
};
const {mpin}=await post('sample/login',{slot:3});
await p.goto(base+'/desk');
await p.selectOption('#lang','en');
await p.click('#start');
await p.waitForFunction(()=>window.u);
async function say(text){
  await p.fill('#words',text);
  const res=p.waitForResponse(r=>r.url().endsWith('/api/turn'));
  const refreshed=p.waitForResponse(r=>r.url().endsWith('/api/status'));
  await p.click('#send');
  const response=await res;
  await refreshed;
  return response.json();
}
const first=await say('Turn off both ATM and POS for Royale');
assert.equal(first.proposal.operation,'atm off');
const call=(await p.locator('a.link').getAttribute('href')).split('#')[1];
async function approve(operation){
  assert.equal((await say('yes')).intent,'approval');
  const {session}=await post('wallet-open',{call});
  const w=await post('wallet',{session});
  assert.equal(w.operation,operation);
  assert.equal(w.target,first.proposal.last4);
  const out=await post('approve',{session,op:w.op,card:w.target,mpin});
  assert.ok(out.receipt);
  return out.receipt;
}
const one=await approve('atm off');
const proposed=p.waitForResponse(r=>r.url().endsWith('/api/turn'));
const second=p.getByRole('button',{name:first.nextCommand});
await second.waitFor();
const refreshed=p.waitForResponse(r=>r.url().endsWith('/api/status'));
await second.click();
assert.equal((await (await proposed).json()).proposal.operation,'pos off');
await refreshed;
const two=await approve('pos off');
assert.notEqual(one,two);
await p.click('#end');
console.log('PASS mobile desk, separate ATM and POS approvals and receipts');
}finally{await browser.close()}
})()
