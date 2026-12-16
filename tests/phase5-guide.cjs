const {chromium}=require('playwright'),fs=require('node:fs');
(async()=>{
const url=process.env.JUDGE_ORIGIN;
if(new URL(url).hostname!=='127.0.0.1')throw Error('localhost only');
const b=await chromium.launch({channel:'chrome',args:['--autoplay-policy=no-user-gesture-required']});
try{
const c=await b.newContext();
if(!(await c.request.post(url+'/api/sample/login',{data:{slot:2},headers:{Origin:url}})).ok())throw Error('login');
for(const lang of process.argv.slice(2)){
const p=await c.newPage();
try{
p.on('response',async r=>{if(r.url().endsWith('/saathi/listen'))console.log(r.status(),await r.text().catch(()=>''))});await p.goto(url);if(process.env.SELECTED)await p.selectOption('#site-language',lang);await p.locator('#saathi #launch').click({timeout:6000});
await p.evaluate(audio=>{
navigator.mediaDevices.getUserMedia=async()=>{
const ctx=new AudioContext({sampleRate:16000});await ctx.resume();
const sink=ctx.createMediaStreamDestination();
const buf=await ctx.decodeAudioData(Uint8Array.from(atob(audio),c=>c.charCodeAt(0)).buffer);
const src=ctx.createBufferSource();src.buffer=buf;src.connect(sink);
const s=buf.getChannelData(0);let i=s.length-1;while(i&&Math.abs(s[i])<.012)i--;
sessionStorage.setItem('endMs',String(performance.timeOrigin+performance.now()+250+i/16));
src.start(ctx.currentTime+.25);return sink.stream;
};
},fs.readFileSync(process.env.CLIPS+'/p5-'+lang+'.wav').toString('base64'));
await p.locator('#saathi #mic').click();
await p.waitForURL('**/desk**',{timeout:12000});
await p.waitForFunction(()=>document.querySelector('#lang')?.value,{},{timeout:4000});
const r=await p.evaluate(()=>[document.querySelector('#lang').value,Math.round(performance.timeOrigin+performance.getEntriesByType('navigation')[0].domContentLoadedEventEnd-Number(sessionStorage.endMs))]);
console.log(lang,r);if(r[0]!==lang)process.exitCode=1;
}catch(e){console.log(lang,e.message.slice(0,120),p.url());process.exitCode=1}
finally{await p.close()}
}
}finally{await b.close()}
})();
