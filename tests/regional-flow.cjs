// SUPERSEDED (15 Dec 2026): written for the earlier sandbox desk (site-language picker on /account, #mic/#testmic
// buttons, pairing-code wallet, sign-out on the desk). That UI no longer exists, so this script cannot pass as written.
// Current coverage: tests/test_regional.py, tests/mic-routing.cjs, tests/judge-browser.cjs, tests/dual-controls.cjs.
// Run against a separate sandbox database. Speech events stand in for device audio.
const {chromium}=require('playwright');
const {execFileSync}=require('node:child_process');
const path=require('node:path');
const assert=require('node:assert/strict');
const samples=require('./regional-calls.json');
const url=process.env.SWARSETU_TEST_URL || 'http://127.0.0.1:8772';
const db=process.env.SWARSETU_TEST_DB;
if(!db)throw Error('Set SWARSETU_TEST_DB to the running test server database path.');
const key=execFileSync('python',[path.resolve(__dirname,'../server.py'),'--db',db,'--operator-key'],{encoding:'utf8'}).trim();
async function journey(browser,code,script){
  const context=await browser.newContext({viewport:{width:360,height:780},isMobile:true,hasTouch:true});
  try{
    await context.addInitScript(()=>{
    window.audio=[];
    const fetchOriginal=window.fetch;
    window.fetch=(url,opts)=>{
      if(url==='/api/speech'){const {text,language,rate}=JSON.parse(opts.body);
        window.audio.push({text,lang:language});}
      return fetchOriginal(url,opts);
    };
      window.SpeechRecognition=class{
        start(){window.recognitionLocale=this.lang;setTimeout(()=>{this.onresult({results:[[{transcript:window.words}]]});this.onend();},10);}
        stop(){} abort(){}
      };
    });
    const p=await context.newPage();await p.goto(url+'/account');
    await p.locator('#site-language').selectOption(code);
    await p.locator('#signup').click();
    await p.locator('#account-form [name=username]').fill('qa'+code+Date.now());
    await p.locator('#account-form [name=password]').fill('Example-Sandbox-Password');
    await p.locator('#submit-account').click();await p.locator('#lang').waitFor();
    assert.equal(await p.locator('#lang').inputValue(),code);
    const pack=await p.evaluate(c=>SWAR_LANGUAGES[c],code);
    await p.locator('.audio-tools summary').click();await p.locator('#sample').click();
    assert.deepEqual(await p.evaluate(()=>audio.at(-1)),{text:pack.sample,lang:pack.locale});
    await p.locator('#start').click();
    async function say(words){await p.evaluate(t=>window.words=t,words);await p.locator('#mic').click();}
    await say(script.question);
    await p.locator('#log a[href*="digital-savings-account"]').waitFor();
    assert.equal(await p.evaluate(()=>window.recognitionLocale),pack.locale);
    assert.equal(await p.locator('#state').innerText(),'idle');
    await say(script.block);await p.locator('#state').filter({hasText:'pending'}).waitFor();
    const open=context.waitForEvent('page');await p.locator('aside a.link').click();const w=await open;
    await w.locator('#pair').fill(await p.locator('#code').innerText());await w.locator('#pass').fill(await p.locator('#pin').innerText());
    await w.locator('#login button').click();await w.getByRole('radio').first().check();
    assert.equal(await w.locator('#approve').innerText(),pack.approve);await w.locator('#approve').click();
    await p.locator('#state').filter({hasText:'Receipt'}).waitFor();
    assert.match(await p.locator('#log .assistant').last().innerText(),/4 2 4 2/);
    await say(script.replacement);await p.locator('#log a').filter({hasText:'CARD-02'}).waitFor();
    const before=await p.evaluate(()=>audio.at(-1));await p.locator('#replay').click();
    assert.deepEqual(await p.evaluate(()=>audio.at(-1)),before);
    await say(script.handoff);await p.locator('#state').filter({hasText:'CASE-'}).waitFor();
    const ref=(await p.locator('#state').innerText()).match(/CASE-[A-F0-9]+/)[0];
    const inbox=await context.newPage();await inbox.goto(url+'/operator');await inbox.locator('#key').fill(key);await inbox.locator('#unlock button').click();
    const entry=inbox.locator('article').filter({hasText:ref});await entry.filter({hasText:pack.name}).waitFor();await entry.getByText('Claim case').click();
    await entry.getByText('Resolve case').click();await entry.filter({hasText:'Resolved'}).waitFor();
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await p.locator('#end').click();console.log('PASS',code,pack.locale);
  }finally{await context.close();}
}
(async()=>{
 const browser=await chromium.launch(process.env.SWARSETU_BROWSER?{executablePath:process.env.SWARSETU_BROWSER}:{});
 try{
  const rows=Object.entries(samples).filter(([code])=>!process.env.SWARSETU_TEST_LANGUAGE || code===process.env.SWARSETU_TEST_LANGUAGE);
  const failures=[];
  for(let i=0;i<rows.length;i+=2){
    const pair=rows.slice(i,i+2);
    const results=await Promise.allSettled(pair.map(([code,script])=>journey(browser,code,script)));
    results.forEach((r,k)=>{if(r.status==='rejected')failures.push([pair[k][0],String(r.reason)]);});
  }
  if(failures.length)throw Error(JSON.stringify(failures));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
