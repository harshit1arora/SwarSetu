const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const url=process.env.JUDGE_ORIGIN;
assert.equal(new URL(url).hostname,'127.0.0.1');
const cases={
 mr:'मला तुमच्या सहाय्यकाशी बोलायचं आहे',hi:'मुझे बैंक से बात करनी है',mix:'Mujhe voice desk kholna hai',
 en:'I want to talk to your assistant',gu:'મારે બેંક સાથે વાત કરવી છે',ta:'குரல் மூலம் பேச வேண்டும்',
 te:'నాకు బ్యాంకుతో మాట్లాడాలి',kn:'ನಾನು ಮಾತನಾಡಲು ಬಯಸುತ್ತೇನೆ',ml:'എനിക്ക് ബാങ്കുമായി സംസാരിക്കണം',
 bn:'আমি কথা বলতে চাই',as:'মই কথা পাতিব বিচাৰোঁ',or:'ମୁଁ କଥା ହେବାକୁ ଚାହୁଁଛି',pa:'ਮੈਂ ਗੱਲ ਕਰਨੀ ਚਾਹੁੰਦਾ ਹਾਂ'
};
(async()=>{
const fs=require('node:fs'),path=require('node:path');
 const folder=path.resolve(__dirname,'../voices/hi');
 const file=fs.readdirSync(folder).filter(x=>x.endsWith('.wav')).map(x=>path.join(folder,x)).sort((a,b)=>fs.statSync(b).size-fs.statSync(a).size)[0];
 const b=await chromium.launch({channel:'chrome',args:['--disable-gpu','--use-file-for-fake-audio-capture='+file,'--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']});
try{
 const p=await b.newPage({viewport:{width:390,height:844}});
 p.setDefaultTimeout(30000);
 const errors=[];p.on('pageerror',e=>errors.push(e.message));

 const login=await p.request.post(url+'/api/sample/login',{data:{slot:2},headers:{Origin:url}});
 assert.ok(login.ok(),String(login.status()));
 const host=p.locator('#saathi');
 for(const mode of (process.env.MIC_ONLY?['mic']:['text','mic'])){
 for(const [code,text] of Object.entries(cases)){
  await p.goto(url,{waitUntil:'domcontentloaded'});
  await host.locator('#launch').click();
  if(mode==='mic'){
   await p.route('**/api/saathi/listen',r=>{
    assert.ok(r.request().postDataBuffer().length>=6400);
    return r.fulfill({json:{text,language:code==='as'?'en':code==='mix'?'hi':code}});
   },{times:1});
   await host.locator('#mic').click();
   await p.waitForTimeout(2700);
   if(await host.locator('#mic').isVisible() && await host.locator('#mic').getAttribute('aria-pressed')==='true' && !await host.locator('#status').evaluate(e=>e.textContent===SiteUI.get().processing))await host.locator('#mic').click();
  }else{
   await host.locator('input').fill(text);
   await host.locator('input').press('Enter');
  }
  await p.waitForURL('**/desk',{waitUntil:'domcontentloaded'});
  await p.waitForFunction(()=>document.querySelector('#lang')?.options.length>1);
  assert.equal(await p.locator('#lang').inputValue(),code);
  await p.goto(url,{waitUntil:'domcontentloaded'});
  await host.locator('#launch').waitFor();
  assert.equal(await p.locator('#site-language').inputValue(),code);
  assert.equal(await p.locator('html').getAttribute('lang'),code==='mix'?'hi-Latn':code);
  assert.deepEqual(errors,[]);console.log(mode,code,'OK');
 }
 }
}finally{await b.close()}
})();
