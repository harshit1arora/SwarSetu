// SUPERSEDED (15 Dec 2026): written for the earlier sandbox desk (site-language picker on /account, #mic/#testmic
// buttons, pairing-code wallet, sign-out on the desk). That UI no longer exists, so this script cannot pass as written.
// Current coverage: tests/test_regional.py, tests/mic-routing.cjs, tests/judge-browser.cjs, tests/dual-controls.cjs.
const {chromium}=require('playwright');
(async()=>{
 const b=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
 try {
 const ctx=await b.newContext({viewport:{width:320,height:730},hasTouch:true,isMobile:true}), p=await ctx.newPage();
 await ctx.addInitScript(()=>{
    window.spoken=[];
    const fetchOriginal=window.fetch;
    window.fetch=(url,opts)=>{
      if(url==='/api/speech'){const {text,language,rate}=JSON.parse(opts.body);
        window.spoken.push({text,rate});}
      return fetchOriginal(url,opts);
    };
   window.SpeechRecognition=class{start(){setTimeout(()=>{this.onresult({results:[[{transcript:window.testInput}]]});this.onend();},10);}stop(){}abort(){}};
 });
 const run=(code,...args)=>require('child_process').execFileSync('python',['-c',code,...args],{encoding:'utf8'}).trim();
 const key=run("import sqlite3;print(sqlite3.connect('work/feature-qa.sqlite3').execute('select key from operator_access').fetchone()[0])");
 await p.goto('http://127.0.0.1:8771/account');
 async function layout(tab){await tab.locator('.site-footer').waitFor({state:'attached'});if(await tab.evaluate(()=>document.documentElement.scrollWidth>innerWidth))throw Error('Horizontal overflow');} await layout(p);const name='swar'+Date.now();
 await p.locator('#signup').click();
 for(let i=0;i<2;i++){
 await p.locator('#account-form [name=username]').fill(name);await p.locator('#account-form [name=password]').fill('Synthetic-test-2026');
 await p.locator('#submit-account').click();
 const logout=p.getByRole('button',{name:/Sign out/});await logout.waitFor();if(i===0)await logout.click();
 }
 console.log('PASS signup, logout, login');
 for(const [lang,report,follow] of [['hi','मेरा पर्स चोरी हो गया है, मेरा डेबिट कार्ड बंद कर दीजिए','नया कार्ड कैसे मँगवा सकती हूँ?'],['en','Someone stole my wallet. Could you freeze my debit card?','How can I get another card in its place?'],['mix','Mera batua chori hua, debit card rok dijiye','Naya debit card issue karane ka process batao.']]){
 await p.setViewportSize({width:{hi:320,en:390,mix:430}[lang],height:780});await layout(p);await p.locator('#lang').selectOption(lang);const tools=p.locator('.audio-tools');if(!await tools.getAttribute('open') && !await p.locator('#sample').isVisible())await tools.locator('summary').click();
 await p.locator('#sample').click();
 await p.evaluate(t=>window.testInput=t,report);await p.locator('#testmic').click();
 await p.locator('#audio-result').filter({hasText:report}).waitFor();
 await p.locator('#start').click();
 async function turn(t){await p.evaluate(t=>window.testInput=t,t);await p.locator('#mic').click();}
 const faq={en:'The four digits for using my ATM card have slipped my mind.',hi:'घर पर वीडियो कॉल करके बचत खाता खोलना संभव है क्या?',mix:'Online savings khata kholne ke liye kaunse papers ready rakhu?'}[lang];
 await turn(faq);
 await p.locator('#log a[href^="https://www.au.bank.in/"]').waitFor();
 if(await p.locator('#state').innerText()!=='idle')throw Error('FAQ changed card state');
 await turn(report);await p.getByText('pending',{exact:true}).waitFor();
 await p.locator('#clock').filter({hasText:'Approval expires'}).waitFor();
 run("import sqlite3,sys;db=sqlite3.connect('work/feature-qa.sqlite3');db.execute('update calls set until=0 where code=?',(sys.argv[1],));db.commit()",await p.locator('#code').innerText());
 await p.locator('#retry').click();await p.getByText('pending',{exact:true}).waitFor();
 const opened=ctx.waitForEvent('page');await p.locator('a.link').click();const bank=await opened;
 await layout(bank);await layout(p);await bank.locator('#pair').fill(await p.locator('#code').innerText());await bank.locator('#pass').fill(await p.locator('#pin').innerText());
 await bank.getByText('Sign in',{exact:true}).click();await bank.getByRole('radio').first().check();await bank.locator('#approve').click();
 await p.locator('#state').filter({hasText:'Receipt'}).waitFor();await turn(follow);await p.getByText(/CARD-02/).waitFor();
 await p.locator('#replay').click();
 const audio=await p.evaluate(()=>window.spoken.slice(-2));if(audio[0].text!==audio[1].text || audio[1].rate>=audio[0].rate)throw Error('Replay mismatch');
 await turn(({hi:'प्रतिनिधि से बात करनी है',en:'speak to an agent',mix:'agent se baat karni hai'})[lang]);
 await p.locator('#state').filter({hasText:'CASE-'}).waitFor();
 const ref=(await p.locator('#state').innerText()).match(/CASE-[A-F0-9]+/)[0];
 const op=await ctx.newPage();await op.goto('http://127.0.0.1:8771/operator');
 await op.locator('#key').fill('incorrect');await op.locator('#unlock button').click();await op.locator('#message').filter({hasText:'Enter your local operator key'}).waitFor();
 await op.locator('#key').fill(key);await op.locator('#unlock button').click();
 const item=op.locator('article').filter({hasText:ref});await item.getByText('Claim case').click();await item.getByText('Resolve case').click();
 await item.filter({hasText:'Resolved'}).waitFor();await layout(op);await op.close();
 console.log(lang,await p.locator('#state').innerText());await p.locator('#end').click();await bank.close();}
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exit(1)});

