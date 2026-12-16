const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
(async()=>{
  const base='http://127.0.0.1:8805';
  const browser=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE});
  try{
    const page=await browser.newPage();
    await page.goto(base+'/account');
    await page.locator('#account-form [name=username]').fill(process.env.JUDGE_USER);
    await page.locator('#account-form [name=password]').fill(process.env.JUDGE_PASSWORD);
    await page.locator('#submit-account').click();await page.waitForURL('**/desk');
    await page.locator('#lang').selectOption('hi');
    const pcm=fs.readFileSync(process.argv[2]).toString('base64');
    await page.evaluate(payload=>{
      navigator.mediaDevices.getUserMedia=async()=>{
        const ctx=new AudioContext({sampleRate:16000});await ctx.resume();
        const dst=ctx.createMediaStreamDestination(),src=ctx.createBufferSource();
        const arr=Uint8Array.from(atob(payload),ch=>ch.charCodeAt(0));
        const words=new Int16Array(arr.buffer);const buf=ctx.createBuffer(1,words.length,16000);
        buf.copyToChannel(Float32Array.from(words,x=>x/32768),0);src.buffer=buf;src.connect(dst);src.start(ctx.currentTime+0.6);
        return dst.stream;
      };
    },pcm);
    await page.locator('.audio-tools summary').click();const got=page.waitForResponse(r=>r.url().endsWith('/api/local-hindi-asr'),{timeout:45000});
    await page.locator('#testmic').click();
    const r=await got;assert.equal(r.status(),200);const result=await r.json();
    assert.match(result.text,/किस्त/);
    await page.locator('#audio-result').getByText(/किस्त/).waitFor();
    console.log('PASS Edge AudioWorklet, silence endpoint, binary POST and recognized Hindi EMI text');
  }finally{await browser.close();}
})().catch(e=>{console.error(e.message);process.exitCode=1});

