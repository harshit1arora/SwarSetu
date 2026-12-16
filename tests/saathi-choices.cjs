const {chromium}=require('playwright'),assert=require('node:assert/strict');
const url=process.env.JUDGE_ORIGIN;
assert.equal(new URL(url).hostname,'127.0.0.1');
(async()=>{
 const b=await chromium.launch({channel:'chrome'});
 try{
 const p=await b.newPage({viewport:{width:360,height:760}});
 const errors=[];p.on('pageerror',e=>errors.push(e.message));
 p.setDefaultTimeout(8000);
 const host=p.locator('#saathi');
 const send=async text=>{
  const input=host.locator('input');
  await input.fill(text);await input.press('Enter');
 };
 await p.goto(url,{waitUntil:'domcontentloaded'});
 await host.locator('#launch').click();
 const langs=await p.locator('#site-language option').evaluateAll(o=>o.map(x=>x.value));
 assert.equal(langs.length,13);
 for(const lang of langs){
   await p.selectOption('#site-language',lang);
   await send('EMI');
   assert.equal(await host.locator('.choices button').count(),3,lang);
   assert.equal(await host.getAttribute('lang'),lang==='mix'?'hi-Latn':lang);
   assert.ok(await host.locator('.choices').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
   await host.locator('[data-choice=cancel]').click();
   assert.equal(await host.locator('.choices').count(),0);
   assert.equal(p.url(),url+'/');
   console.log(lang,'OK');
 }
 await p.selectOption('#site-language','en');
 await send('balance and transactions');
 assert.equal(await host.locator('[data-choice=transactions]').count(),1);
 await send('cancel');
 await send('second');
 assert.equal(p.url(),url+'/');
 await send('EMI');
 await send('my PIN is 1234');
 assert.equal(await host.locator('.choices').count(),0);
 assert.equal(await host.locator('.user').last().innerText(),'••••');
 await send('EMI');
 await send('not the first, second');
 await p.waitForURL('**/explore#calculator');
 await p.goto(url,{waitUntil:'domcontentloaded'});
 await host.locator('#launch').click();
 await send('ईएमआई');
 await send('तारीख');
 await p.waitForURL('**/account');
 assert.equal(await p.evaluate(()=>JSON.parse(sessionStorage.getItem('saathi-topic')).topic),'emi');
 assert.deepEqual(errors,[]);
 console.log('Follow-ups OK');
 }finally{await b.close()}
})();
