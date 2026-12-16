const assert = require('node:assert/strict');
global.sampleRate = 16000;
global.AudioWorkletProcessor = class {
  constructor(){this.events=[]; this.port={postMessage:d=>this.events.push(d)};}
};
let Capture;
global.registerProcessor=(_,C)=>Capture=C;
require('../frontend/js/hindi-capture.js');
function feed(c,ms,amplitude=0){
  const frame=new Float32Array(128).fill(amplitude);
  for(let t=0;t<ms;t+=8) if(!c.process([[frame]]))return false;
  return true;
}
for(const fast of [true,false]){
  const c=new Capture({processorOptions:{speculate:true}});
  feed(c,600,.1);
  assert(feed(c,400));
  assert(c.events.some(e=>e.snapshot));
  if(fast)c.port.onmessage({data:{fast:1}});
  assert.equal(feed(c,680),!fast);
  if(!fast)assert.equal(feed(c,600),false);
  console.log('Endpoint ms',c.events.at(-1).quietMs);
}
const c=new Capture({processorOptions:{speculate:true}});
feed(c,500,.1);
feed(c,840);
feed(c,600,.2);
assert(c.events.some(e=>e.resumed));
feed(c,440);
c.port.onmessage({data:{fast:1}});
assert(feed(c,720));
assert.equal(feed(c,500),false);
assert(c.events.at(-1).pcm.some(x=>x>6000));
console.log('Resumed speech invalidates stale result');
const short=new Capture({processorOptions:{speculate:true}});
feed(short,320,.1);feed(short,160);
assert(short.events.some(x=>x.snapshot));
short.port.onmessage({data:{short:1}});
assert(feed(short,384)); // still listening at 544 ms
assert.equal(feed(short,8),false);
assert.equal(short.events.at(-1).quietMs,552);
console.log("Short confirmation endpoint ms",short.events.at(-1).quietMs);
const correction=new Capture({processorOptions:{speculate:true}});
feed(correction,320,.1);feed(correction,200);
correction.port.onmessage({data:{short:1}});
feed(correction,500,.1);
correction.port.onmessage({data:{short:1}});
assert(feed(correction,900));
assert(!correction.events.some(e=>e.pcm));

const noisy=new Capture({processorOptions:{speculate:true}});
feed(noisy,500,.009);
feed(noisy,500,.016);
assert.equal(noisy.heard,false);
feed(noisy,660,.075);
assert.equal(feed(noisy,1600,.016),false);
assert(noisy.events.at(-1).pcm.length>0);
console.log('Adaptive floor ignored background hum and detected louder speech');
