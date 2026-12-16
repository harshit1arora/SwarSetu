const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
function setup(){
 const items=new Map(),callbacks={};
 const el=()=>({append(){},addEventListener(){}});
 const env={
  sessionStorage:{getItem:k=>items.get(k),setItem:(k,v)=>items.set(k,v)},
  window:el(),document:{getElementById:()=>null,createElement:el,addEventListener:(k,f)=>callbacks[k]=f},
  location:{pathname:'/desk',search:'',hash:''},fetch:async url=>{
    if(url==='abort')throw Object.assign(Error('cancelled'),{name:'AbortError'});
    return new Response('',url==='failed'?{status:502}:url==='paid'?{headers:{'X-Voice-Cost-INR':'0.25'}}:{});
  }
 };
 const stats=vm.runInNewContext(fs.readFileSync(__dirname+'/../frontend/js/metrics.js','utf8')+'\nJourneyStats',env);
 return {stats,callbacks,read:()=>JSON.parse(items.get('swarsetu.metrics.v1'))};
}
test('counts outcomes once per call, caps timings, keeps private text out',()=>{
 const {stats,read,callbacks}=setup();
 stats.navigate('/desk');callbacks.DOMContentLoaded();callbacks.DOMContentLoaded();
 stats.start();
 for(let i=0;i<110;i++)stats.turn({intent:'loan',text:'private'},i);
 stats.turn({intent:'handoff'},50);stats.turn({intent:'handoff'},10);
 stats.turn({intent:'clarify'},12);stats.turn({intent:'not_in_kb'},20);
 const m=read();
 assert.equal(m.arrivals,1);assert.equal(m.escalations,1);assert.equal(m.reads,1);
 assert.equal(m.api.length,100);assert.equal(m.unsupported,1);assert.equal(m.clarify,1);
 assert.ok(!JSON.stringify(m).includes('private'));
});
test('distinguishes missing rates, priced calls, failures and aborted previews',async()=>{
 const {stats,read}=setup();
 for(const url of ['paid','unpriced','failed'])await stats.provider(url,{});
 await assert.rejects(stats.provider('abort',{}));
 const m=read();
 assert.equal(m.cost,0.25);assert.equal(m.priced,1);assert.equal(m.unpriced,1);assert.equal(m.failures,1);
});
