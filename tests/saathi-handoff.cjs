const {chromium}=require('playwright'),assert=require('node:assert/strict');
const url=process.env.JUDGE_ORIGIN;
assert.equal(new URL(url).hostname,'127.0.0.1');
const trials={en:'When is my next EMI due?',hi:'मेरी अगली ईएमआई कब है?',mix:'Meri agli EMI kab hai?',mr:'माझा पुढचा हप्ता कधी आहे?',gu:'મારો હપ્તો ક્યારે છે?',ta:'எனது அடுத்த தவணை எப்போது?',te:'నా వాయిదా ఎప్పుడు?',kn:'ನನ್ನ ಕಂತು ಯಾವಾಗ?',ml:'എന്റെ അടുത്ത തവണ എപ്പോൾ?',bn:'আমার পরের কিস্তি কবে?',as:'মোৰ কিস্তি কেতিয়া?',pa:'ਮੇਰੀ ਅਗਲੀ ਕਿਸ਼ਤ ਕਦੋਂ ਹੈ?',or:'ମୋର କିସ୍ତି କେବେ?'};
(async()=>{
 const b=await chromium.launch({channel:'chrome'});
 try{
 const p=await b.newPage({viewport:{width:360,height:790}});
 p.setDefaultTimeout(10000);
 const errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 await p.route('**/api/voice/speak**',r=>r.abort());
 await p.route('**/api/speech',r=>r.abort());
 let turns=0;
 p.on('request',r=>{if(r.url()===url+'/api/turn')turns++});
 for(const [lang,q] of Object.entries(trials)){
 try{
 await p.goto(url,{waitUntil:'domcontentloaded'});
 await p.locator('#saathi #launch').click();
 const input=p.locator('#saathi input');await input.fill(q);await input.press('Enter');
 if(lang==='en'){
 await p.waitForURL('**/account');
 await p.locator('.sample-list button').first().click();
 await p.locator('.sample-done a').click();
 }
 await p.waitForURL('**/desk');
 assert.equal(await p.inputValue('#lang'),lang);
 const button=p.locator('#saathi-continue');
 await button.waitFor({state:'visible'});
 assert.equal(await p.evaluate(()=>sessionStorage.getItem('saathi-topic')),null);
 assert.ok(await button.evaluate(el=>el.getBoundingClientRect().right<=innerWidth));
 const before=turns;
 const reply=p.waitForResponse(r=>r.url()===url+'/api/turn').then(r=>r.json()).catch(()=>null);
 await button.click();
 const r=await reply;
 console.log(lang,r?.intent,r?.text?.slice(0,70));
 assert.equal(turns,before+1);
 assert.equal(r?.intent,'loan');
 assert.equal(r.lang,lang);
 assert.match(r.text,/2027/);
 assert.match(r.text,/150/);
 assert.equal(await button.isVisible(),false);
 }catch(e){console.log('FAIL',lang,p.url(),e.message.slice(0,115));process.exitCode=1;}
 }
 for(const [q,expected] of [['my balance','balance'],['show my recent transactions','transactions'],['block my card',null],['my balance 123456','private'],['do not open my balance','private']]){
   const before=turns;
   await p.goto(url,{waitUntil:'domcontentloaded'});
   await p.locator('#saathi #launch').click();
   const input=p.locator('#saathi input');await input.fill(q);await input.press('Enter');
   if(expected==='private'){
     assert.equal(p.url(),url+'/');
     assert.equal(await p.evaluate(()=>sessionStorage.getItem('saathi-topic')),null);
   }else{
     await p.waitForURL('**/desk');
     const button=p.locator('#saathi-continue');
     await button.waitFor({state:'attached'});
     assert.equal(await button.isVisible(),!!expected);
     if(expected){
       assert.match(await button.innerText(),new RegExp(expected,'i'));
       await p.reload({waitUntil:'domcontentloaded'});
       await button.waitFor({state:'attached'});
       assert.equal(await button.isVisible(),false);
     }
   }
   assert.equal(turns,before);
 }
 assert.deepEqual(errors,[]);
 }finally{await b.close()}
})();
