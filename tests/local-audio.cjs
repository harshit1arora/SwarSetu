const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch(process.env.SWARSETU_BROWSER?{executablePath:process.env.SWARSETU_BROWSER}:{});
 try{
 const page=await browser.newPage({viewport:{width:390,height:800}});
 await page.addInitScript(()=>{
   Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>[],cancel(){}}});
   window.played=[];
   const start=AudioBufferSourceNode.prototype.start;
   AudioBufferSourceNode.prototype.start=function(...args){
     const data=this.buffer.getChannelData(0);
     const energy=data.reduce((sum,v)=>sum+v*v,0)/data.length;
     const result=start.apply(this,args);
     window.played.push({duration:this.buffer.duration,energy,state:this.context.state});
     return result;
   };
 });
 await page.goto((process.env.SWARSETU_TEST_URL||'http://127.0.0.1:8765')+'/account');  // / is the public landing page
 await page.locator('#signup').click();
 await page.locator('#account-form [name=username]').fill('audio'+Date.now());
 await page.locator('#account-form [name=password]').fill('Sandbox-Audio-Test');
 await page.locator('#submit-account').click();
 await page.locator('.audio-tools summary').click();
 const codes=await page.locator('#lang option').evaluateAll(opts=>opts.map(o=>o.value));
 async function check(button){
   const prev=await page.evaluate(()=>played.length);
   await page.locator(button).click();
   await page.waitForFunction(n=>played.length>n,prev);
   const frame=await page.evaluate(()=>played.at(-1));
   assert.ok(frame.duration>0.3 && frame.energy>0.00001 && frame.state==='running');
 }
 for(const code of codes){
   await page.locator('#lang').selectOption(code);
   await check('#sample');
   console.log('Verified local audio:',code);
 }
 await check('#start');await check('#replay');await page.locator('#end').click();
 console.log('Verified live greeting and replay');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
