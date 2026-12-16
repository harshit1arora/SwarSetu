// Dedicated mic stream with endpointing after the caller finishes a phrase.
const LocalHindiMic=(()=>{
  // Transfer the local interruption monitor to the next listening turn. No
  // playback samples are connected to the transcription worklet.
  let warm, expiry;
  // The fast path is for complete, high-confidence read-only questions.
  // It only adjusts silence timing. It never invokes a banking operation.
  const short=/^(?:yes|no|yeah|yep|nope|haan|han|nahi|nahin|ji haan|हाँ|हां|जी हाँ|जी हां|नहीं|होय|नाही|હા|ના|ஆம்|இல்லை|అవును|కాదు|ಹೌದು|ಇಲ್ಲ|അതെ|ഇല്ല|হ্যাঁ|না|হয়|নহয়|ਹਾਂ|ਨਹੀਂ|ହଁ|ନା)[.!।,]*$/iu;
  const read=/(?:balance|emi|instalments?|बैलेंस|बैलन्स|किस्त|ईएमआई|शिल्लक|બેલેન્સ|இருப்பு|బ్యాలెన్స్|బాలెన్స్|ಬ್ಯಾಲೆನ್ಸ್|ബാലൻസ്|ব্যালেন্স|বেলেঞ্চ|বেলেন্স|টকা|ਬੈਲੇਂਸ|ବାଲାନ୍ସ)/iu;
  const question=/(?:what|when|how|कब|कितन|kab|kitn|कधी|किती|કેટલ|ક્યારે|எவ்வளவு|எப்போது|ఎంత|ఎప్పుడు|ಎಷ್ಟು|ಯಾವಾಗ|എത്ര|എപ്പോൾ|কত|কবে|কিমান|কেতিয়া|ਕਿੰਨ|ਕਦੋਂ|କେତେ|କେବେ)/iu;
  const sensitive=/(?:card|block|cancel|pay|transfer|otp|pin|cvv|instead|actually|sorry|rather|correction|wait|nahi|नहीं|नाही|रुको|कार्ड|ब्लॉक|रोक|भेज|કાર્ડ|அட்டை|கார்டு|కార్డు|ಕಾರ್ಡ್|കാർഡ്|কার্ড|কাৰ্ড|ਕਾਰਡ|କାର୍ଡ|\p{N})/iu;
  const complete=/(?:\?|है|हैं|hai|hain|due|left|balance|आहे|છે|இருக்கு|எவ்வளவு|ఉంది|ఎంత|ಇದೆ|ಎಷ್ಟು|ഉണ്ട്|എത്രയാണ്|আছে|কত|কিমান|ਹੈ|ଅଛି|କେତେ)[।.?]?$/iu;
  function endpoint(text,confidence){
    const q=text.trim();
    if(confidence!=null&&confidence<.7)return null;
    if(/(?:^|\s)(?:sorry|actually|i mean|wait|no wait|मतलब|सॉरी|रुको|mera matlab|nahi nahi|और|aur|and|plus|आणि|અને|மற்றும்|మరియు|ಮತ್ತು|আর|আৰু|ਅਤੇ|ଏବଂ)[.…।,!?]*$/iu.test(q))return 'unfinished';
    if(short.test(q))return 'short';
    // Punctuation inserted by ASR does not make "meri next EMI" a complete question.
    if(/(?:my next|मेरी अगली|meri next|मेरी next)[.।?]*$/iu.test(q))return 'unfinished';
    if(/(?:emi|ईएमआई|ई एम आई|नेक्स्ट एमी|अगली एमी)[.।?]*$/iu.test(q)&&!question.test(q))return 'unfinished';
    if(/^(?:uh[, ]+)?(?:what(?:'s| is)|when is) my next emi[?.]*$/iu.test(q)||
       /^(?:मेरी |meri )?(?:अगली |नेक्स्ट |next )?(?:emi|ईएमआई|एमी) (?:कब|kab|किस तारीख को) (?:due )?(?:है|hai|कटेगी)[.।?]*$/iu.test(q)||
       /^(?:loan|लोन) के बारे में[.।?]*$/iu.test(q)||
       /^(?:no|नहीं|nahi)?[, ]*(?:थैंक यू|thank you|धन्यवाद|शुक्रिया|thanks|shukriya|dhanyavaad)(?: सो मच| so much)?[.।!]*$/iu.test(q))return 'fast';
    return read.test(q)&&question.test(q)&&!sensitive.test(q)&&complete.test(q)?'fast':null;
  }
  // Accept Latin transliteration and code mixing. Do not reinterpret unrelated
  // scripts or replace the recogniser's choice with a different banking action.
  const scripts={hi:/\p{Script=Devanagari}/u,mix:/\p{Script=Devanagari}/u,mr:/\p{Script=Devanagari}/u,
    gu:/\p{Script=Gujarati}/u,ml:/\p{Script=Malayalam}/u,as:/\p{Script=Bengali}/u,bn:/\p{Script=Bengali}/u,
    ta:/\p{Script=Tamil}/u,te:/\p{Script=Telugu}/u,kn:/\p{Script=Kannada}/u,pa:/\p{Script=Gurmukhi}/u,or:/\p{Script=Oriya}/u};
  function transcript(text,lang){
    const clean=String(text??'').normalize('NFC').replace(/[\u200b\ufeff]/g,'').replace(/\s+/gu,' ').trim();
    // Discard decoder loops, but keep repeated confirmations and account digits.
    if(/([\p{L}\p{M}]{1,12})\1{5,}/u.test(clean)||/(?:^|\s)([\p{L}\p{M}]+)(?:[,\s]+\1){5,}(?:$|[,\s])/iu.test(clean))return '';
    if(!scripts[lang])return clean;
    const letters=clean.match(/\p{L}/gu)||[];
    if(letters.some(c=>!scripts[lang].test(c)&&!/\p{Script=Latin}/u.test(c)))return '';
    return clean;
  }
  function finalDelay(text,confidence,normal){
    // Native engines have already waited for silence before a final segment.
    const kind=endpoint(text,confidence);
    return kind==='unfinished'?Math.max(normal,2100):kind==='short'?150:kind==='fast'?350:normal;
  }
  function discard(){
    clearTimeout(expiry);
    warm?.stream.getTracks().forEach(t=>t.stop());
    warm?.context.close().catch(()=>{});
    warm=null;
  }
  function listen(final,failed,end,groqLanguage,onLevel,draft,sarvam=false,groqBackup=false,light=false){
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
        const resp=await (typeof JourneyStats==="undefined"?fetch:JourneyStats.provider)(endpoint,{method:'POST',headers:{'Content-Type':'application/octet-stream'},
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
        if(warm && warm.stream.active && warm.context.state==='running'){
          ({stream,context}=warm);
          clearTimeout(expiry);warm=null;
        }else{
          discard();
          stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});
          if(stopped){release();return;}
          context=new AudioContext({sampleRate:16000});
          await context.audioWorklet.addModule('/hindi-capture.js');
          if(stopped)return;
          await context.resume();
          if(stopped)return;
        }
        node=new AudioWorkletNode(context,'hindi-capture',{processorOptions:{limit:groqLanguage?30:12,speculate:!!groqLanguage&&!light,preview:!!(groqLanguage&&draft&&!light&&!sarvam)}});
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
            // A draft only adjusts timing. The final turn still goes through the normal policy and wallet.
            const kind=endpoint(q,result.confidence);
            if(kind)node.port.postMessage({[kind]:data.sequence});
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
            // Retain a quarter second of endpoint padding. Silence was already timed locally.
            if(light&&data.quietMs>250){
              const trim=Math.floor((data.quietMs-250)*context.sampleRate/1000);
              if(trim<data.pcm.length)data.pcm=data.pcm.slice(0,-trim);
            }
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
    let stream,context,frame,input,ready=false,closed=false;
    function abort(){
      closed=true;cancelAnimationFrame(frame);
      stream?.getTracks().forEach(t=>t.stop());context?.close().catch(()=>{});
    }
    async function start(){
      try{
        stream=await navigator.mediaDevices.getUserMedia({audio:{
          echoCancellation:true,noiseSuppression:true,autoGainControl:true}});
        if(closed){abort();return;}
        context=new AudioContext({sampleRate:16000});
        context.audioWorklet?.addModule('/hindi-capture.js').then(()=>{ready=true;}).catch(()=>{});
        const analyser=context.createAnalyser();analyser.fftSize=1024;
        input=context.createMediaStreamSource(stream);input.connect(analyser);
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
    function handoff(){
      if(closed||!ready||!stream?.active||context.state!=='running'){abort();return;}
      closed=true;cancelAnimationFrame(frame);input.disconnect();
      discard();warm={stream,context};
      expiry=setTimeout(discard,1500);
    }
    start();return {abort,handoff};
  }
  return {listen,monitor,discard,finalDelay,endpoint,transcript};
})();
