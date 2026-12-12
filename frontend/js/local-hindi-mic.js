// Dedicated mic stream with endpointing after the caller finishes a phrase.
const LocalHindiMic=(()=>{
  function listen(final,failed,end,groqLanguage,onLevel){
    const controller=new AbortController();
    let stream,context,node,stopped=false;
    function release(){
      node?.disconnect();stream?.getTracks().forEach(track=>track.stop());context?.close().catch(()=>{});
    }
    function abort(){stopped=true;controller.abort();release();}
    async function capture(){
      try{
        stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});
        if(stopped){release();return;}
        context=new AudioContext({sampleRate:16000});
        await context.audioWorklet.addModule('/hindi-capture.js');
        if(stopped)return;
        await context.resume();
        node=new AudioWorkletNode(context,'hindi-capture',{processorOptions:{limit:groqLanguage?30:12}});
        const mic=context.createMediaStreamSource(stream);
        mic.connect(node);node.connect(context.destination);
        node.port.onmessage=async({data})=>{
          if(stopped)return;
          if(typeof data==="number"){onLevel?.(data);return;}
          release();
          try{
            if(!data.length){failed('no-speech');return;}
            const resp=await fetch(groqLanguage?'/api/groq-asr?lang='+encodeURIComponent(groqLanguage):'/api/local-hindi-asr',{method:'POST',headers:{'Content-Type':'application/octet-stream'},signal:AbortSignal.any([controller.signal,AbortSignal.timeout(15000)]),body:data});
            if(!resp.ok)throw Error();
            const r=await resp.json();
            if(!stopped){if(r.text)final(r.text,r.confidence);else failed('no-speech');}
          }catch{if(!stopped)failed('unavailable');}finally{if(!stopped)end();}
        };
      }catch{release();if(!stopped){failed('unavailable');end();}}
    }
    capture();return {abort};
  }
  return {listen};
})();
