/* Local manual test. No microphone permission is granted by the test.
   The tester starts the call. Only aggregate timing and intent are logged. */
const {chromium}=require('playwright'),assert=require('node:assert/strict');
const url=process.env.JUDGE_ORIGIN;
assert.equal(new URL(url).hostname,'127.0.0.1');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:false});
 const c=await browser.newContext({viewport:null});
 const login=await c.request.post(url+'/api/sample/login',{data:{slot:1},headers:{Origin:url}});
 assert.ok(login.ok());
 const page=await c.newPage();
 await page.addInitScript(()=>localStorage.setItem('swarsetu-call-language','en'));
 await page.exposeFunction('recordTime',(ms,lang,method)=>console.log('Timing',lang,Math.round(ms),method));
 page.on('response',async r=>{
   try{
     if(r.url()===url+'/api/turn'){
       const body=await r.json();console.log('Turn',body.intent,body.lang);
     }
     if(r.url().startsWith(url+'/api/')&&r.status()>=400)console.log(new URL(r.url()).pathname,r.status());
   }catch{}
 });
 await page.goto(url+'/desk?voicecheck=1',{waitUntil:'domcontentloaded'});
 await page.evaluate(()=>{
   new PerformanceObserver(list=>{for(const e of list.getEntriesByName('swarsetu.voice.response'))window.recordTime(e.duration,e.detail.code,e.detail.method)}).observe({type:'measure'});
 });
 console.log('Ready for manual start');
 await page.waitForEvent('close',{timeout:0});
 await browser.close();
})();
