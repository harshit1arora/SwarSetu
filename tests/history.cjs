const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.SWARSETU_BROWSER || undefined});
 try{
 const p=await b.newPage({viewport:{width:390,height:800}});
 const url=process.env.SWARSETU_TEST_URL || 'http://127.0.0.1:8774';
 await p.goto(url+'/desk');assert.ok(p.url().endsWith('/account'));  // signed out: the desk redirects to log in
 const name='fresh'+Date.now();
 async function credentials(){await p.locator('#account-form [name=username]').fill(name);await p.locator('#account-form [name=password]').fill('Temporary-Sandbox-Password');await p.locator('#submit-account').click();await p.locator('#start').waitFor();}
 await p.locator('#signup').click();await credentials();
 await p.locator('#lang').selectOption('en');await p.locator('#new-chat').click();
 await p.locator('#words').fill('I forgot my debit card PIN');await p.locator('#send').click();
 await p.locator('#log a').waitFor();await p.locator('#new-chat').click();
 await p.waitForFunction(()=>!document.querySelector('#log').innerText.includes('forgot'));
 await p.locator('#end').click();
 await p.goto(url+'/');await p.locator('.profile-menu button').waitFor({state:'attached'});
 // The desk has no site header: sign out with the home page's profile-menu button (inside the collapsed menu at phone width).
 await p.evaluate(()=>document.querySelector('.profile-menu button').click());await p.waitForURL('**/account');
 await p.goto(url+'/history');assert.ok(p.url().endsWith('/account'));  // signed out: history redirects to log in
 await credentials();
 await p.goto(url+'/history');await p.locator('.history-entry').filter({hasText:'forgot'}).click();
 await p.locator('#history-log a').waitFor();
 assert.equal(await p.locator('.history-entry').count(),2);
 console.log('PASS signed-out redirect; authenticated new chat; source link and private transcript restored after login');
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exit(1)});
