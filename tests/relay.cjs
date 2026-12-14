// Disposable local stand-in with sample login. Both microphones use synthetic audio.
const {chromium}=require('playwright'),assert=require('node:assert/strict');
const base=process.env.JUDGE_ORIGIN;
assert.equal(new URL(base).hostname,'127.0.0.1');
(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']});
  try{
    const desk=await browser.newPage(), staff=await browser.newPage();
    for(const p of [desk,staff]){
      p.setDefaultTimeout(14000);
      p.on('pageerror',e=>console.error(e.message));
      await p.addInitScript(()=>{
        window.RTCPeerConnection=class extends RTCPeerConnection{
          constructor(...args){super(...args);window.pc=this;}
        };
      });
    }
    const ok=await desk.request.post(base+'/api/sample/login',{data:{slot:3},headers:{Origin:base}});
    assert.equal(ok.status(),200);
    await desk.goto(base+'/desk');
    await desk.selectOption('#lang','en');
    await desk.click('#start');
    await desk.waitForSelector('#log .assistant');
    await desk.fill('#words','I want to talk to a human');
    const transfer=desk.waitForResponse('**/api/turn');
    await desk.click('#send');
    const {case:ref}=await (await transfer).json();
    assert.ok(ref);
    await staff.goto(base+'/operator');
    await staff.fill('#key',process.env.TEST_OPERATOR);
    await staff.click('#unlock button');
    const card=staff.locator('#cases article').filter({hasText:ref});
    await card.getByText('Claim case').click();
    await card.getByText('Invite to audio call').click();
    await desk.getByText('Join live support audio').click();
    for(const p of [desk,staff]){
      await p.waitForFunction(async()=>window.pc?.connectionState==='connected' &&
        [...(await pc.getStats()).values()].some(s=>s.type==='inbound-rtp'&&s.kind==='audio'&&s.bytesReceived>0));
    }
    await desk.click('#end');
    for(const p of [desk,staff])await p.waitForFunction(()=>pc.connectionState==='closed');
    console.log('PASS operator claim, consent, two-way audio packets, both disconnected');
  }finally{await browser.close();}
})().catch(e=>{console.error(e.message.slice(0,425));process.exitCode=1});
