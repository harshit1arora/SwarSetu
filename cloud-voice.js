/* Short-lived provider tokens stay in memory. The SDK streams mic audio and playback. */
const CloudVoice=(()=>{
  let config, expiry=0, loading, sdkLoad, speaker, synth;
  async function ready(){
    if(Date.now()<expiry)return config;
    loading ||= (async()=>{
      const r=await fetch('/api/cloud-speech',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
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
    sc.speechSynthesisVoiceName=locale+'-'+voices[locale]+'Neural';
    return sc;
  }
  function stop(){const output=speaker,engine=synth;speaker=synth=null;output?.pause();engine?.close();output?.close();}
  function speak(c,text,locale,onStart,onError,onEnd){
    const dest=new SpeechSDK.SpeakerAudioDestination();
    speaker=dest;dest.onAudioStart=onStart;
    const t=new SpeechSDK.SpeechSynthesizer(setup(c,locale),SpeechSDK.AudioConfig.fromSpeakerOutput(dest));
    synth=t;
    dest.onAudioEnd=()=>{if(synth===t){stop();onEnd();}};
    t.speakTextAsync(text,r=>{if(r.reason===SpeechSDK.ResultReason.Canceled&&synth===t){stop();onError();}},()=>{if(synth===t){stop();onError();}});
  }
  function listen(c,locale,partial,final,error,end){
    const rec=new SpeechSDK.SpeechRecognizer(setup(c,locale),SpeechSDK.AudioConfig.fromDefaultMicrophoneInput());
    let closed=false, stopping=false, result='';
    function close(deliver) {
      if(closed)return;
      closed=true;
      rec.close();
      end();
      if(deliver){if(result)final(result);else error('no-speech');}
    }
    function finish(){
      if(closed||stopping)return;
      stopping=true;
      rec.stopContinuousRecognitionAsync(()=>close(true),()=>close(true));
    }
    rec.recognizing=(_,e)=>{if(!closed)partial(e.result.text);};
    rec.recognized=(_,e)=>{
      if(e.result.reason===SpeechSDK.ResultReason.RecognizedSpeech){
        result=e.result.text;
        finish();
      }
    };
    rec.canceled=()=>{if(!closed){close(false);error();}};
    rec.sessionStopped=()=>close(true);
    rec.startContinuousRecognitionAsync(()=>{},()=>{if(!closed){close(false);error();}});
    return {abort:()=>close(false),stop:finish};
  }
  return {ready,speak,stop,listen};
})();
