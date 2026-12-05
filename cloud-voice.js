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
  function stop(){speaker?.pause();synth?.close();speaker?.close();speaker=synth=null;}
  function speak(c,text,locale,onStart,onError){
    const dest=new SpeechSDK.SpeakerAudioDestination();
    speaker=dest;dest.onAudioStart=onStart;
    const t=new SpeechSDK.SpeechSynthesizer(setup(c,locale),SpeechSDK.AudioConfig.fromSpeakerOutput(dest));
    synth=t;
    dest.onAudioEnd=()=>{if(synth===t)stop();};
    t.speakTextAsync(text,r=>{if(r.reason===SpeechSDK.ResultReason.Canceled&&synth===t){stop();onError();}},()=>{if(synth===t){stop();onError();}});
  }
  function listen(c,locale,partial,final,error,end){
    const rec=new SpeechSDK.SpeechRecognizer(setup(c,locale),SpeechSDK.AudioConfig.fromDefaultMicrophoneInput());
    rec.recognizing=(_,e)=>partial(e.result.text);
    let ended=false;
    const close=()=>{if(!ended){ended=true;rec.close();end();}};
    rec.recognizeOnceAsync(r=>{close();if(r.reason===SpeechSDK.ResultReason.RecognizedSpeech)final(r.text);else error('No speech recognized');},e=>{close();error(String(e));});
    return {abort:close,stop:close};
  }
  return {ready,speak,stop,listen};
})();
