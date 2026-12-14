// Dedicated mic stream with endpointing after the caller finishes a phrase.
const LocalHindiMic=(()=>{
  function listen(final,failed,end,groqLanguage,onLevel,draft,sarvam=false,groqBackup=false){
    const controller=new AbortController();
    let stream,context,node,stopped=false,previewBusy=false,finalizing=false;
    const url=sarvam?'/api/voice/recognize?lang='+encodeURIComponent(groqLanguage):groqLanguage?'/api/groq-asr?lang='+encodeURIComponent(groqLanguage):'/api/local-hindi-asr';
    let candidate,previewGeneration=0;
    async function transcribe(data,timeout,signal=controller.signal,endpoint=url){
      const cancel=new AbortController();
      const abort=()=>cancel.abort();
      const timer=setTimeout(abort,timeout);
      const sources=new Set([controller.signal,signal]);
      for(const source of sources){
        if(source.aborted)abort();
        source.addEventListener('abort',abort,{once:true});
      }
      try{
        const resp=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/octet-stream'},
          signal:cancel.signal,body:data});
        if(!resp.ok)throw Error('Transcription unavailable');
        return await resp.json();
      }finally{
        clearTimeout(timer);
        for(const source of sources)source.removeEventListener('abort',abort);
      }
    }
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
        node=new AudioWorkletNode(context,'hindi-capture',{processorOptions:{limit:groqLanguage?30:12,speculate:!!groqLanguage,preview:!!(groqLanguage&&draft)}});
        const mic=context.createMediaStreamSource(stream);
        mic.connect(node);node.connect(context.destination);
        node.port.onmessage=async({data})=>{
          if(stopped)return;
          if(typeof data==="number"){onLevel?.(data);return;}
          if(data.resumed){candidate?.cancel.abort();candidate=null;return;}
          if(data.snapshot){
            const cancel=new AbortController();
            const current=candidate={cancel};
            current.result=transcribe(data.snapshot,3500,cancel.signal).catch(()=>null);
            const result=await current.result;
            if(stopped||finalizing||current!==candidate||!result?.text)return;
            const q=result.text.trim();
            ++previewGeneration;draft?.(q);
            // Shorten the silence window only for complete, read-only questions.
            const read=/(?:balance|emi|instalments?|बैलेंस|किस्त|ईएमआई|शिल्लक|બેલેન્સ|இருப்பு|బ్యాలెన్స్|ಬ್ಯಾಲೆನ್ಸ್|ബാലൻസ്|ব্যালেন্স|বেলেঞ্চ|ਬੈਲੇਂਸ|ବାଲାନ୍ସ)/iu;
            const question=/(?:what|when|how|कब|कितन|kab|kitn|कधी|किती|કેટલ|ક્યારે|எவ்வளவு|எப்போது|ఎంత|ఎప్పుడు|ಎಷ್ಟು|ಯಾವಾಗ|എത്ര|എപ്പോൾ|কত|কবে|কিমান|কেতিয়া|ਕਿੰਨ|ਕਦੋਂ|କେତେ|କେବେ)/iu;
            const sensitive=/(?:card|block|cancel|pay|transfer|otp|pin|cvv|कार्ड|ब्लॉक|रोक|भेज|કાર્ડ|கார்டு|కార్డు|ಕಾರ್ಡ್|കാർഡ്|কার্ড|ਕਾਰਡ|କାର୍ଡ|\p{N})/iu;
            if(read.test(q)&&question.test(q)&&!sensitive.test(q)
              && /(?:\?|है[।]?|हैं[।]?|hai|hain|due|left|balance)$/iu.test(q)){
              node.port.postMessage({fast:data.sequence});
            }
            return;
          }
          if(data.preview){
            // At most one preview in flight. Only the complete recording can initiate a turn.
            if(previewBusy||finalizing)return;
            previewBusy=true;
            const previewId=++previewGeneration;
            try{
              const interim=await transcribe(data.preview,2800);
              if(!stopped&&!finalizing&&previewId===previewGeneration&&interim.text)draft(interim.text);
            }catch{}finally{previewBusy=false;}
            return;
          }
          finalizing=true;release();
          try{
            if(!data.pcm.length){failed('no-speech');return;}
            const endedAt=performance.now()-data.quietMs;
            const draftResult=await candidate?.result;
            if(stopped)return;
            let r=draftResult;
            if(!r?.text){
              try{r=await transcribe(data.pcm,7500);}
              catch(error){
                if(stopped||!sarvam||!groqBackup||['auto','or','as'].includes(groqLanguage))throw error;
                r=await transcribe(data.pcm,8000,controller.signal,'/api/groq-asr?lang='+encodeURIComponent(groqLanguage));
              }
            }
            if(!stopped){if(r.text)final(r.text,r.confidence,endedAt);else failed('no-speech');}
          }catch{if(!stopped)failed('unavailable');}finally{if(!stopped)end();}
        };
      }catch(error){release();if(!stopped){failed(error.name==='NotAllowedError'?'not-allowed':'unavailable');end();}}
    }
    capture();return {abort};
  }
  // Monitor locally. Never upload the assistant's playback as a caller turn.
  function monitor(interrupt){
    let stream,context,frame,closed=false;
    function abort(){
      closed=true;cancelAnimationFrame(frame);
      stream?.getTracks().forEach(t=>t.stop());context?.close().catch(()=>{});
    }
    async function start(){
      try{
        stream=await navigator.mediaDevices.getUserMedia({audio:{
          echoCancellation:true,noiseSuppression:true,autoGainControl:false}});
        if(closed){abort();return;}
        context=new AudioContext();
        const analyser=context.createAnalyser();analyser.fftSize=1024;
        context.createMediaStreamSource(stream).connect(analyser);
        const samples=new Float32Array(analyser.fftSize);
        let since=0,noise=.008;
        const start=performance.now();
        function tick(now){
          if(closed)return;
          analyser.getFloatTimeDomainData(samples);
          const rms=Math.sqrt(samples.reduce((sum,x)=>sum+x*x,0)/samples.length);
          if(now-start<220||rms<Math.max(.035,noise*3)){
            noise=.93*noise+.07*rms;since=0;
          }else{
            since=since||now;
            if(now-since>=180){interrupt();return;}
          }
          frame=requestAnimationFrame(tick);
        }
        frame=requestAnimationFrame(tick);
      }catch{abort();}
    }
    start();return {abort};
  }
  return {listen,monitor};
})();
