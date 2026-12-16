const {chromium}=require('playwright'),assert=require('node:assert/strict');
const url=process.env.JUDGE_ORIGIN;
assert.equal(new URL(url).hostname,'127.0.0.1');
(async()=>{
 const b=await chromium.launch({channel:'chrome'});try{
 const p=await b.newPage({viewport:{width:320,height:610}});
 await p.goto(url,{waitUntil:'domcontentloaded'});
 const h=p.locator('#saathi');await h.locator('#launch').click();await h.locator('#senior').click();
 const warnings={en:'Someone asked for my OTP',hi:'मेरी स्क्रीन साझा करें',mix:'Koi OTP mang raha hai',as:'ওটিপি বিচাৰিছে',bn:'ওটিপি চাইছে',ta:'ஓடிபி கேட்கிறார்',gu:'ઓટીપી માંગે છે',mr:'ओटीपी मागत आहे',or:'ଓଟିପି ମାଗିଛନ୍ତି',te:'ఓటీపీ అడుగుతున్నారు',kn:'ಒಟಿಪಿ ಕೇಳುತ್ತಿದ್ದಾರೆ',ml:'ഒടിപി ചോദിക്കുന്നു',pa:'ਓਟੀਪੀ ਮੰਗ ਰਿਹਾ ਹੈ'};
 for(const [code,q] of Object.entries(warnings)){
   await p.selectOption('#site-language',code);
   const count=await h.locator('[role=alert]').count();
   await h.locator('input').fill(q);
   await h.locator('input').press('Enter');
   assert.equal(await h.locator('[role=alert]').count(),count+1,code);
   const dims=await h.locator('#panel').evaluate(el=>[el.clientWidth,el.scrollWidth,el.querySelector('main').clientHeight,el.querySelector('form').scrollWidth]);
   console.log(code,dims);
   if(dims[1]>dims[0]||dims[2]<70)process.exitCode=1;
 }
 }finally{await b.close()}
})();
