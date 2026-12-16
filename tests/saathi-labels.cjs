const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const url=process.env.JUDGE_ORIGIN;
assert.equal(new URL(url).hostname,'127.0.0.1');
(async()=>{
 const b=await chromium.launch({channel:'chrome',args:['--disable-gpu']});
 try{
 const p=await b.newPage({viewport:{width:390,height:844}});
 const errors=[];p.on('pageerror',e=>errors.push(e.message));
 const login=await p.request.post(url+'/api/sample/login',{data:{slot:2},headers:{Origin:url}});
 assert.ok(login.ok());
 for(const dest of ['/','/desk','/bank','/history','/explore']){
 await p.goto(url+dest,{waitUntil:'domcontentloaded'});
 const picker=p.locator(dest==='/desk'?'#lang':'#site-language');
 await picker.waitFor({state:'attached'});
 const codes=await picker.locator('option').evaluateAll(nodes=>nodes.map(n=>n.value).filter(v=>v!=='auto'));
 assert.equal(codes.length,13);
 for(const code of codes){
 await picker.selectOption(code);
 const info=await p.evaluate(()=>[document.documentElement.lang,document.querySelector('h1').textContent,document.querySelector('.site-footer h2')?.textContent,document.body.innerText.includes('undefined')]);
 assert.ok(info[0].startsWith(code==='mix'?'hi':code),JSON.stringify([dest,code,info]));
 assert.ok(info[1]&&!info[3],JSON.stringify([dest,code,info]));
 if(dest!=='/'&&!['en','mix'].includes(code))assert.notEqual(info[2],'Voice desk');
 }
 assert.deepEqual(errors,[]);
 console.log(dest,'13 language changes passed');
 }
 }finally{await b.close()}
})();
