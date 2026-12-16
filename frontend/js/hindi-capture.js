class HindiCapture extends AudioWorkletProcessor{
  constructor(options){super();this.speculate=options.processorOptions?.speculate;
    this.port.onmessage=({data})=>{if(!this.candidate)return;
      if(data.short===this.candidate)this.short=true;
      if(data.unfinished===this.candidate)this.unfinished=true;
      if(data.fast===this.candidate)this.fast=true;};
    this.floor=.003;this.attempts=0;this.limit=options.processorOptions?.limit||12;this.preview=options.processorOptions?.preview;this.nextPreview=sampleRate*1.1;this.blocks=[];this.heard=false;this.total=0;this.nextLevel=0;this.quiet=0;}
  process(inputs){
    const frame=inputs[0]?.[0];if(!frame)return true;
    this.total+=frame.length;
    const rms=Math.sqrt(frame.reduce((sum,x)=>sum+x*x,0)/frame.length);
    if(this.total>=this.nextLevel){this.port.postMessage(rms);this.nextLevel=this.total+sampleRate/12;}
    // Learn low background noise without training on speech or suppressing a loud onset.
    const thresholdRms=Math.max(.012,Math.min(.028,this.floor*2.4));
    if(rms<thresholdRms)this.floor=.94*this.floor+.06*rms;
    if(rms>thresholdRms){if(this.candidate)this.port.postMessage({resumed:true});
      this.unfinished=false;this.fast=false;this.short=false;this.candidate=0;if(!this.heard)this.onset=this.total;this.heard=true;this.quiet=0;}else this.quiet+=frame.length;
    this.blocks.push(Int16Array.from(frame,x=>Math.round(Math.max(-1,Math.min(1,x))*32767)));
    if(!this.heard&&this.blocks.length>32)this.blocks.shift();
    if(this.preview&&this.heard&&this.blocks.length*frame.length>=sampleRate*.85&&this.total>=this.nextPreview&&this.quiet<sampleRate*.4){
      this.nextPreview=this.total+sampleRate*1.7;
      const recent=this.blocks.slice(-Math.ceil(sampleRate*8/frame.length));
      const preview=new Int16Array(recent.length*frame.length);
      recent.forEach((block,i)=>preview.set(block,i*frame.length));
      this.port.postMessage({preview},[preview.buffer]);
    }
    // Snapshot only after silence. A resumed phrase invalidates the entire draft.
    if(this.speculate && this.heard && !this.candidate && this.attempts<2 && this.quiet>=sampleRate*(this.total-this.onset-this.quiet<sampleRate*1.2 ? .16 : .20)){
      this.candidate=++this.attempts;
      const snapshot=new Int16Array(this.blocks.length*frame.length);
      this.blocks.forEach((b,i)=>snapshot.set(b,i*frame.length));
      this.port.postMessage({snapshot,sequence:this.candidate},[snapshot.buffer]);
    }
    // Keep more room for a trailing syllable in noise or after a resumed phrase.
    const clean=this.floor<.009&&this.attempts===1;
    const threshold=sampleRate*(this.unfinished?2.1:this.short?0.55:this.fast?(clean?0.65:0.84):1.5);
    if(this.total>=sampleRate*this.limit||(this.heard&&this.quiet>threshold)){
      const complete=this.heard&&this.quiet>threshold;
      const pcm=new Int16Array(complete?this.blocks.reduce((s,b)=>s+b.length,0):0);
      if(complete){let pos=0;for(const block of this.blocks){pcm.set(block,pos);pos+=block.length;}}
      this.port.postMessage({pcm,quietMs:this.quiet*1000/sampleRate},[pcm.buffer]);return false;
    }
    return true;
  }
}
registerProcessor('hindi-capture',HindiCapture);
