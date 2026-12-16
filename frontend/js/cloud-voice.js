/* Short-lived provider tokens stay in memory. The SDK streams mic audio and playback. */
const CloudVoice=(()=>{
  let config, expiry=0, loading, sdkLoad, speaker, synth, speechDeadline;
  async function ready(){
    if(Date.now()<expiry)return config;
    loading ||= (async()=>{
      const r=await fetch('/api/cloud-speech',{method:'POST',signal:AbortSignal.timeout(5000),headers:{'Content-Type':'application/json'},body:'{}'});
      if(!r.ok)throw Error('Speech provider unavailable');
      const c=await r.json();
      if(c.enabled&&!window.SpeechSDK){
        sdkLoad ||= new Promise((resolve,reject)=>{
          const script=document.createElement('script');
          script.src='/speech-sdk.js';script.onload=resolve;script.onerror=()=>{sdkLoad=null;reject(Error('Speech SDK unavailable'));};
          document.head.append(script);
        });
        await sdkLoad;
      }
      config=c;expiry=Date.now()+(c.enabled?480000:30000);return c;
    })();
    try{return await loading;}finally{loading=null;}
  }
  const voices={'en-IN':'Neerja','hi-IN':'Swara','bn-IN':'Tanishaa','gu-IN':'Dhwani','kn-IN':'Sapna','ml-IN':'Sobhana','mr-IN':'Aarohi','ta-IN':'Pallavi','te-IN':'Shruti','pa-IN':'Vaani','as-IN':'Yashica','or-IN':'Subhasini'};
  function setup(c,locale){
    const sc=SpeechSDK.SpeechConfig.fromAuthorizationToken(c.token,c.region);
    sc.speechRecognitionLanguage=locale;
    sc.setProperty('Speech_SegmentationSilenceTimeoutMs','550');
    sc.outputFormat=SpeechSDK.OutputFormat.Detailed;
    sc.speechSynthesisVoiceName=locale+'-'+voices[locale]+'Neural';
    return sc;
  }
  function stop(){clearTimeout(speechDeadline);const output=speaker,engine=synth;speaker=synth=null;output?.pause();engine?.close();output?.close();}
  function speak(c,text,locale,onStart,onError,onEnd,rate=1.25){
    const dest=new SpeechSDK.SpeakerAudioDestination();
    speaker=dest;dest.onAudioStart=()=>{clearTimeout(speechDeadline);onStart();};
    const t=new SpeechSDK.SpeechSynthesizer(setup(c,locale),SpeechSDK.AudioConfig.fromSpeakerOutput(dest));
    synth=t;
    speechDeadline=setTimeout(()=>{if(synth===t){stop();onError();}},5500);
    dest.onAudioEnd=()=>{if(synth===t){stop();onEnd();}};
    const escaped=text.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
    const ssml=`<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="${locale}"><voice name="${locale}-${voices[locale]}Neural"><prosody rate="${rate>=1?'+':''}${Math.round((rate-1)*100)}%">${escaped}</prosody></voice></speak>`;
    t.speakSsmlAsync(ssml,r=>{if(r.reason===SpeechSDK.ResultReason.Canceled&&synth===t){stop();onError();}},()=>{if(synth===t){stop();onError();}});
  }
  function listen(c,locale,partial,final,error,end){
    const rec=new SpeechSDK.SpeechRecognizer(setup(c,locale),SpeechSDK.AudioConfig.fromDefaultMicrophoneInput());
    let closed=false, stopping=false, silence, result='', confidence;
    const watchdog=setTimeout(()=>{if(!closed){close(false);error('timeout');}},25000);
    function close(deliver) {
      if(closed)return;
      closed=true;clearTimeout(silence);clearTimeout(watchdog);
      rec.close();
      if(deliver){if(result)final(result,confidence);else error('no-speech');}
      end();
    }
    function finish(){
      if(closed||stopping)return;
      stopping=true;
      rec.stopContinuousRecognitionAsync(()=>close(true),()=>close(true));
    }
    rec.recognizing=(_,e)=>{if(!closed&&!stopping){clearTimeout(silence);partial((result+' '+e.result.text).trim());}};
    rec.recognized=(_,e)=>{
      if(e.result.reason===SpeechSDK.ResultReason.RecognizedSpeech){
        result=(result+' '+e.result.text).trim();partial(result);
        try{
          const detail=e.result.properties.getProperty(SpeechSDK.PropertyId.SpeechServiceResponse_JsonResult);
          const score=JSON.parse(detail).NBest?.[0]?.Confidence;
          if(Number.isFinite(score))confidence=Math.min(confidence??1,score);
        }catch{}
        clearTimeout(silence);silence=setTimeout(finish,typeof LocalHindiMic==='undefined'?950:LocalHindiMic.finalDelay(result,confidence,950));
      }
    };
    rec.canceled=()=>{if(!closed){close(false);error();}};
    rec.sessionStopped=()=>close(true);
    rec.startContinuousRecognitionAsync(()=>{},()=>{if(!closed){close(false);error();}});
    return {abort:()=>close(false),stop:finish};
  }
  return {ready,speak,stop,listen};
})();
