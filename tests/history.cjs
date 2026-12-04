const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.SWARSETU_BROWSER || undefined});
 try{
 const p=await b.newPage({viewport:{width:390,height:800}});
 const url=process.env.SWARSETU_TEST_URL || 'http://127.0.0.1:8774';
 await p.goto(url);assert.ok(p.url().endsWith('/account'));
 const name='fresh'+Date.now();
 async function credentials(){await p.locator('[name=username]').fill(name);await p.locator('[name=password]').fill('Temporary-Sandbox-Password');await p.locator('#submit-account').click();await p.locator('#start').waitFor();}
 await p.locator('#signup').click();await credentials();
 await p.locator('#lang').selectOption('en');await p.locator('#new-chat').click();
 await p.locator('#words').fill('I forgot my debit card PIN');await p.locator('#send').click();
 await p.locator('#log a').waitFor();await p.locator('#new-chat').click();
 await p.waitForFunction(()=>!document.querySelector('#log').innerText.includes('forgot'));
 await p.locator('#end').click();
 await p.getByRole('button',{name:/Sign out/}).click();await credentials();
 await p.goto(url+'/history');await p.locator('.history-entry').filter({hasText:'forgot'}).click();
 await p.locator('#history-log a').waitFor();
 assert.equal(await p.locator('.history-entry').count(),2);
 console.log('PASS signed-out redirect; authenticated new chat; source link and private transcript restored after login');
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exit(1)});
