const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const origin=process.env.JUDGE_ORIGIN;
assert.equal(new URL(origin).hostname,'127.0.0.1');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',args:['--disable-gpu']});
 try{
 const p=await browser.newPage({viewport:{width:390,height:840}});
 const errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 async function ask(q,path,lang){
   await p.goto(origin,{waitUntil:'domcontentloaded'});
   await p.locator('#saathi #launch').click();
   const input=p.locator('#saathi input');
   await input.fill(q);await input.press('Enter');
   await p.waitForURL(origin+path,{waitUntil:'domcontentloaded'});
   assert.equal(await p.evaluate(()=>localStorage.getItem('swarsetu-call-language')),lang);
   console.log(path,lang);
 }
 await ask('আগৰ কথাৰ ইতিহাস খোলক','/account','as');
 await p.locator('.sample-list button').first().click();
 await p.locator('.sample-done a').click();
 await p.waitForURL('**/history',{waitUntil:'domcontentloaded'});
 assert.equal(await p.locator('#site-language').inputValue(),'as');
 await ask('Meri profile kholo','/profile','mix');
 await ask('मुझे उत्पाद दिखाओ','/explore#products','hi');
 await ask('વારંવાર પૂછાતા પ્રશ્નો','/explore#faq','gu');
 await ask('मंजुरी उघडा','/bank','mr');
 await ask('ਸਹਾਇਤਾ ਲਈ ਮਦਦ','/explore#resources','pa');
 await ask('open EMI calculator','/explore#calculator','en');
 await p.goto(origin,{waitUntil:'domcontentloaded'});
 await p.locator('#saathi #launch').click();
 for(const q of ['do not open my profile','মোৰ প্ৰফাইল নোখোলক','my PIN is 1234']){
  const input=p.locator('#saathi input');await input.fill(q);await input.press('Enter');
  assert.equal(p.url(),origin+'/');
 }
 assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})();
