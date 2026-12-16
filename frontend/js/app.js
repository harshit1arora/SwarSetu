const el = id => document.getElementById(id);
async function api(path, data) {
  const response = await fetch('/api/' + path, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const value = await response.json();
  if(response.status===403 && !location.pathname.startsWith('/account')){location.replace('/account');throw Error('Sign in first.');}
  if (!response.ok) throw Error(value.error || 'Request failed');
  return value;
}
if (el('start')) callDesk(); else bankApp();
function stateLabel(state,ui) {
  return ({pending:ui.pending,succeeded:ui.blocked,declined:ui.same,expired:ui.same,cancelled:ui.same})[state] || ui.ready;
}
function countdown(until) {
  const seconds = Math.max(0, Math.ceil(until - Date.now()/1000));
  el('clock').textContent = until ? '⏱ '+Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0') : '';
}
function callDesk() {
  let lastReply, operation, awaitingAgent=false, hangup;
  const join=document.createElement('button');
  join.hidden=true;join.type='button';
  el('end').after(join);
  async function pollAgent(id){
    const send=payload=>api('relay',{call:id,...payload});
    const invite=await send({signal:'poll'});
    if(call!==id||hangup||closing)return;
    if(invite.stage==='Resolved')awaitingAgent=false;
    join.hidden=!invite.sdp;
    join.onclick=()=>{
      if(call!==id||busy||closing||hangup||!invite.sdp)return;
      cancelMic();stopAudio();busy=true;setPhase('waiting');
      select.disabled=el('replay').disabled=el('send').disabled=el('words').disabled=true;
      join.textContent=SiteUI.get(current()).leave;
      el('voice-status').textContent=SiteUI.get(current()).shared;
      hangup=startRelay(send,false,invite,()=>{
        hangup=null;join.hidden=true;join.textContent=SiteUI.get(current()).join;
        if(call!==id)return;
        busy=false;select.disabled=el('replay').disabled=el('send').disabled=el('words').disabled=false;
        setPhase('ready');scheduleListening();
      });
      join.onclick=hangup;
    };
  }
  const audioDesk=window.DeskAudio;
  let call, timer, recognition, lastState, busy=false;
  const speech = window.speechSynthesis;
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const select=el('lang');
  // Auto-detect is the default: the caller's first words pick the language. A named language is an override.
  select.replaceChildren(new Option('Auto-detect language','auto'),...Object.entries(SWAR_LANGUAGES).map(([id,p])=>new Option(p.name,id)));
  select.value=localStorage.getItem('swarsetu-call-language') || 'auto';
  if(!select.value)select.value='auto';
  let detected='en';
  const current=()=>select.value==='auto'?detected:select.value;
  const pack=()=>SWAR_LANGUAGES[current()];
  const locale=()=>pack().locale;
  let nextCard, nextButton;
  let closing=false, phase='idle', micEpoch=0, statusEpoch=0, statusApplied=0, lastStatus, inlineCard;
  const ui=()=>pack().ui;
  const live=document.createElement('section'),exportBox=document.createElement('section');
  live.className='ss-panels';live.id='live-bank';live.hidden=true;
  live.setAttribute('aria-live','polite');live.setAttribute('aria-atomic','true');
  el('log').closest('.conversation-panel').before(live,exportBox);
  el('log').setAttribute('role','log');
  const resetPanel=()=>LiveDesk.draw(live,[],current());
  let lastExport;
  function receiptPanel(s){
    const kind=s.state==='succeeded'?'receipt':'pending';
    if(kind==='receipt'&&(!s.receipt||!s.last4))return;
    LiveDesk.draw(live,[{kind,suffix:s.last4||s.target,operation:s.operation,operationLabel:s.operationLabel,receipt:s.receipt}],current());
  }
  let restartTimer, micUnavailable=false, speechRetries=0, cloudPauseUntil=0;
  const senior=document.createElement('button');
  senior.type='button';senior.id='desk-senior';
  const simple=document.createElement('p');
  el('lang').after(senior,simple);
  senior.onclick=Assistance.toggle;
  function accessible(){
    const a=Assistance.labels(current());
    senior.textContent='Aa · '+a[0];
    senior.setAttribute('aria-pressed',String(Assistance.senior()));
    simple.hidden=!Assistance.senior()||!!call;
    simple.textContent=a[8];
  }
  const emiPrompt={
    en:'When is my next EMI due?',hi:'मेरी अगली ईएमआई कब है?',mix:'Meri next EMI kab due hai?',
    mr:'माझा पुढचा हप्ता कधी आहे?',gu:'મારો આગામી હપ્તો ક્યારે છે?',ta:'எனது அடுத்த தவணை எப்போது?',
    te:'నా తదుపరి వాయిదా ఎప్పుడు?',kn:'ನನ್ನ ಮುಂದಿನ ಕಂತು ಯಾವಾಗ?',ml:'എന്റെ അടുത്ത ഗഡു എപ്പോഴാണ്?',
    bn:'আমার পরের কিস্তি কবে?',as:'মোৰ পৰৱৰ্তী কিস্তি কেতিয়া?',pa:'ਮੇਰੀ ਅਗਲੀ ਕਿਸ਼ਤ ਕਦੋਂ ਹੈ?',or:'ମୋର ପରବର୍ତ୍ତୀ କିସ୍ତି କେବେ?'
  };
  const guided=document.createElement('button');
  guided.id='saathi-continue';
  guided.type='button';
  guided.hidden=true;
  el('start').after(guided);
  let handoff;
  try{
    const raw=sessionStorage.getItem('saathi-topic');
    sessionStorage.removeItem('saathi-topic');
    const value=JSON.parse(raw);
    if(value&&value.lang===current()&&['emi','balance','transactions'].includes(value.topic))handoff=value;
  }catch{/* Storage is optional. */}
  function guidedQuestion(){
    if(!handoff||handoff.lang!==current()||!Number.isFinite(handoff.at)||
      Date.now()<handoff.at||Date.now()-handoff.at>300000)return '';
    return handoff.topic==='emi'?emiPrompt[current()]:pack().suggestions.examples[handoff.topic==='balance'?1:2];
  }
  guided.onclick=()=>{
    const question=guidedQuestion();
    if(question&&!call&&!busy)startCall(null,question);
    else guided.hidden=true;
  };
  function renderPrimary() {
    accessible();
    el('voice-wave').hidden=!call;
    el('voice-wave').dataset.phase=phase;
    for(const button of el('suggest-list').children)button.disabled=!call||busy||phase==='waiting';
    const question=guidedQuestion();
    guided.hidden=!!call||!question;
    guided.disabled=phase==='waiting';
    if(question){
      const label=document.createElement('strong');
      label.textContent='Saathi · '+pack().start;
      const prompt=document.createElement('span');
      prompt.textContent=question;
      guided.replaceChildren(label,prompt);
    }
    el('start').hidden=Boolean(call);
    el('start').disabled=phase==='waiting';
    el('start').textContent=pack().start;
    if(!call&&phase==='idle')Assistance.point(guided.hidden?el('start'):guided);
    el('voice-status').textContent=call?({listen:ui().listen,speaking:ui().speaking,waiting:ui().processing})[phase]||'':'';
  }
  function scheduleListening(delay=0){
    clearTimeout(restartTimer);
    if(call && !phoneMode && !micUnavailable && !busy && phase==='ready'){
      restartTimer=setTimeout(()=>{if(call&&!busy&&phase==='ready'&&!recognition)listen(false);},delay);
    }
  }
  function cancelMic(){
    LocalHindiMic.discard();
    clearTimeout(restartTimer);
    el('live-draft').textContent='';micEpoch++;
    const active=recognition;recognition=null;active?.abort();
  }
  function showMicLevel(level){
    if(phase==='listen')audioDesk?.mic(level);
    if(phase==='speaking')audioDesk?.level(level*9);
    if(phase==='listen'||phase==='speaking')el('voice-wave').style.setProperty('--amplitude',Math.min(1,0.12+level*8));
  }
  function setPhase(value){
    if(value!=='speaking')audioDesk?.level(0);
    if(value!=='listen')audioDesk?.mic(0);
    phase=value;
    const wave=el('voice-wave');
    wave.tabIndex=value==='speaking'?0:-1;
    wave.setAttribute('aria-hidden',String(value!=='speaking'));
    wave.setAttribute('role','button');
    wave.title=wave.ariaLabel=SiteUI.get(current()).interrupt;el('voice-wave').style.removeProperty('--amplitude');renderPrimary();
  }
  const originals=new Map();
  let subject='';
  function suggest(){
    const labels=pack().suggestions;
    const [card,balance,transactions]=labels.examples;
    const loan=emiPrompt[current()],left=Assistance.labels(current())[7];
    const options=({loan:[left,balance,transactions],balance:[transactions,loan,card],
      transactions:[balance,loan,card],confirm:[],approval:[],approval_wait:[],fraud_warning:[],close:[]})[subject]||labels.examples;
    el('voice-suggestions').hidden=!options.length;
    el('suggest-label').textContent=labels.label;
    el('suggest-list').replaceChildren(...options.map(text=>{
      const button=document.createElement('button');
      button.type='button';button.textContent=text;
      button.disabled=!call||busy;
      button.onclick=()=>{if(call&&!busy)turn(text);};
      return button;
    }));
  }
  function localize(){
    resetPanel();
    if(lastExport&&!call){exportBox.replaceChildren();LiveDesk.summary(exportBox,lastExport,current(),api);}
    el('words').setAttribute('aria-label',pack().placeholder||pack().conversation);
    el('lang').setAttribute('aria-label',pack().name);
    el('log').setAttribute('aria-label',pack().conversation);
    live.setAttribute('aria-label',pack().desk||pack().conversation);
    for(const id of ['end','replay','send','bank','retry']){
      const node=id==='bank'?document.querySelector('a.link'):el(id);
      if(!originals.has(id))originals.set(id,node.textContent);
      node.textContent=pack()[id] || originals.get(id);
    }
    el('audio-choice').textContent=({
      en:'Prefer a matching on-device voice for faster replies',hi:'तेज़ जवाब के लिए फ़ोन की आवाज़ का उपयोग करें',
      mix:'Fast replies ke liye phone ki voice use karein',gu:'ઝડપી જવાબ માટે ફોનનો અવાજ વાપરો',
      mr:'जलद उत्तरासाठी फोनचा आवाज वापरा',ta:'விரைவான பதிலுக்கு சாதனத்தின் குரலைப் பயன்படுத்தவும்',
      te:'త్వరిత సమాధానం కోసం ఫోన్ వాయిస్ వాడండి',kn:'ತ್ವರಿತ ಉತ್ತರಕ್ಕೆ ಫೋನಿನ ಧ್ವನಿ ಬಳಸಿ',
      ml:'വേഗത്തിൽ മറുപടി ലഭിക്കാൻ ഫോണിലെ ശബ്ദം ഉപയോഗിക്കുക',bn:'দ্রুত উত্তরের জন্য ফোনের কণ্ঠ ব্যবহার করুন',
      pa:'ਤੇਜ਼ ਜਵਾਬ ਲਈ ਫ਼ੋਨ ਦੀ ਆਵਾਜ਼ ਵਰਤੋ',as:'দ্ৰুত উত্তৰৰ বাবে ফোনৰ কণ্ঠ ব্যৱহাৰ কৰক',
      or:'ଶୀଘ୍ର ଉତ୍ତର ପାଇଁ ଫୋନର ସ୍ୱର ବ୍ୟବହାର କରନ୍ତୁ'
    })[current()];
    suggest();
    renderPrimary();
    if(lastStatus)renderStatus(lastStatus);else el('state').textContent=ui().ready;
    if(!call){el('hint').textContent='';const empty=el('log').querySelector('.muted');if(empty)empty.textContent=ui().ready;}
    document.querySelector('.audio-tools p').textContent=[pack().sampleLabel,pack().testLabel].join(' → ');
    document.querySelector('aside small').textContent=pack().cardApproval;
    document.querySelector('aside h2+p').textContent=pack().approval || ui().review;
    el('words').placeholder=pack().placeholder || 'Type a message';
    el('new-chat').textContent='＋ '+pack().newChat;
    document.querySelector('.chat-actions a').textContent=pack().history+' ↗';
    document.documentElement.lang=current()==='mix'?'hi-Latn':current();
    SiteUI.render(current());
    if(!hangup)join.textContent=SiteUI.get(current()).join;
    el('words').setAttribute('aria-label',pack().placeholder);
    const labels=pack();
    document.title=labels.desk+' · SwarSetu';
    for(const [selector,text] of [
      ['.desk-title h1',labels.desk],['.intro p',labels.home.heroLede],
      ['.bar h2',labels.conversation],['aside h2',labels.cardApproval],
      ['.audio-tools summary',labels.audioTools],['#sample',labels.sampleLabel],
      ['#testmic',labels.testLabel],['#launch-status',labels.ui.processing]
    ]){
      const node=document.querySelector(selector);
      if(node&&text)node.textContent=text;
    }
    select.setAttribute('aria-label',labels.home.navLanguage);
    el('log').lang=locale();
    localStorage.setItem('swarsetu-call-language',select.value);
  }
  localize();
  select.addEventListener('change',()=>{
    handoff=null;
    if(select.value==='auto')detected='en';
    cancelMic();stopAudio();lastReply=null;el('replay').disabled=true;
    if(call){micUnavailable=false;setPhase(busy?'waiting':'ready');scheduleListening();}
    localize();
  });
  const phrase = (english, hindi, mixed) => ({en:english, hi:hindi, mix:mixed})[current()];
  function line(who,text) {
    const p=document.createElement('p'), label=document.createElement('strong');
    p.className=who==='Caller'?'caller':who==='Assistant'?'assistant':'source';label.textContent=who==='Assistant'?'SwarSetu':ui().you; p.append(label,document.createTextNode(text));el('log').append(p);el('log').scrollTop=el('log').scrollHeight;
  }
  // Warm handoff: show the caller what the human team will see. Text only (never innerHTML).
  function handoffCard(packet,ref) {
    const box=document.createElement('div');box.className='handoff';
    const t=SiteUI.get(current());
    const title=document.createElement('strong');title.textContent=pack().home.topicHuman+' · '+(packet.team||pack().home.footHelp)+(ref?' · '+ref:'');
    const list=document.createElement('dl');
    for(const [name,value] of [[t.customer,packet.customer],[t.verified,packet.verifiedBy||(packet.verified?'✓':'✗')],
        [pack().home.navLanguage,packet.language],[pack().home.tagIntent,(packet.intents||[]).join(', ')],[t.request,packet.request],[t.summary,packet.summary]]){
      if(!value)continue;
      const dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=name;dd.textContent=value;list.append(dt,dd);
    }
    box.append(title,list);el('log').append(box);el('log').scrollTop=el('log').scrollHeight;
  }
  function say(text,endedAt,slowReplay=false) {
    line('Assistant',text);
    lastReply = {text, language:locale(),code:current()};
    el('replay').disabled = false;
    play(text, locale(), slowReplay?Math.min(.91,Number(pace.value)):Number(pace.value), current(),endedAt);
  }
  let context, source, pending, generation=0, timing=null, phoneMode=false;
  function delivery(interrupted){
    const m=timing;timing=null;
    if(!m||!m.call)return;
    const total=Math.max(m.first,Math.round(performance.now()-m.start));
    performance.measure('swarsetu.voice.'+(interrupted?'interrupted':'complete'),{start:m.start,end:m.start+total});
    api('audio',{call:m.call,first:m.first,total,interrupted}).catch(()=>{});
  }
  let interruptMonitor;
  function releaseMonitor(){
    interruptMonitor?.abort();interruptMonitor=null;
  }
  function interrupt(){
    if(closing||!call||phase!=='speaking')return;
    // Keep the permissioned stream open between interruption and the next turn.
    delivery(true);interruptMonitor?.handoff();interruptMonitor=null;
    stopAudio();scheduleListening(0);
  }
  const wave=el('voice-wave');
  wave.onclick=interrupt;
  wave.onkeydown=e=>{if(phase==='speaking'&&['Enter',' '].includes(e.key)){e.preventDefault();interrupt();}};
  function stopAudio(){
    releaseMonitor();
    timing=null;generation++;CloudVoice.stop();
    if(phase==='speaking')setPhase(call?'ready':'idle');
    pending?.abort();pending=null;
    if(source){source.stop();source=null;}
    speech?.cancel();
  }
  function prepareAudio(){
    const AudioEngine=window.AudioContext || window.webkitAudioContext;
    if(!AudioEngine)return;
    context ||= new AudioEngine();
    if(context.state==='suspended')context.resume().catch(()=>{});
  }
  function indianVoice(language,localOnly=false){
    const matches=(speech?.getVoices()||[]).filter(v=>
      (!localOnly||v.localService)&&v.lang.replace('_','-').toLowerCase()===language.toLowerCase());
    const preferred=/female|swara|neerja|aditi|veena|dhwani|aarohi|pallavi|shruti|sapna|sobhana|tanishaa|vaani|yashica|subhasini|lekha|heera|raveena/i;
    return matches.find(v=>preferred.test(v.name))||matches.find(v=>!/\bmale\b|madhur|prabhat|ravi|hemant/i.test(v.name));
  }
  // The first sentence is synthesised and played while the rest is still being synthesised, so speech starts
  // without waiting for the whole reply's audio. A barge-in (stopAudio) aborts both requests.
  function firstSentence(text){
    const m=/^(.{12,}?[.!?।])\s+(\S[\s\S]*)$/.exec(text);
    return m?[m[1],m[2]]:[text];
  }
  async function localPlayback(text,language,rate,id,code,started){
    if(id!==generation)return;
    try{
      prepareAudio();
      if(!context)throw Error('Audio playback is unavailable in this browser.');
      pending=new AbortController();
      const signal=pending.signal;
      async function loadReply(text){
        const body=JSON.stringify({text,language,rate,code});
        // Never persist private replies or reuse a buffer across turns, calls or speeds.
        const reply=lastReply;
        let buffer=reply?.audioKey===body?reply.audioBuffer:null;
        if(!buffer){
          const provider=await CloudVoice.ready().catch(()=>null);
          if(id!==generation)return;
          let response;
          if(provider?.sarvam&&code!=='as'){
            try{
              const audio=await (typeof JourneyStats==='undefined'?fetch:JourneyStats.provider)('/api/voice/speak?lang='+encodeURIComponent(code),
                {method:'POST',headers:{'Content-Type':'application/json'},body,signal:signal});
              if(audio.ok)response=audio;
            }catch{}
            if(id!==generation)return;
          }

          if(!response){
            const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(body))),n=>n.toString(16).padStart(2,'0')).join('');
            let cache;
            try{cache=await caches.open('swarsetu-public-audio-v1');}catch{}
            const key='/offline-audio/'+hash;
            if(id!==generation)return;
            response=await cache?.match(key);
            if(!response){
              response=await fetch('/api/speech',{method:'POST',headers:{'Content-Type':'application/json'},body,signal:signal});
              if(!response.ok)throw Error('Recording unavailable.');
              if(cache&&response.headers.get('X-SwarSetu-Public-Audio')==='1')void cache.put(key,response.clone()).catch(()=>{});
            }
          }
          buffer=await context.decodeAudioData(await response.arrayBuffer());
          if(id!==generation)return;
          if(call&&reply&&reply===lastReply&&reply.code===code){
            reply.audioKey=body;
            reply.audioBuffer=buffer;
          }
        }
        return buffer;
      }
      function startBuffer(buffer,local,done){
        if(id!==generation||signal.aborted)return;
        if(context.state!=='running')throw Error('Tap Replay or Play sample to enable sound.');
        const next=context.createBufferSource();next.buffer=buffer;
        if(local)next.playbackRate.value=rate/1.05;
        const analyser=context.createAnalyser();
        analyser.fftSize=256;
        next.connect(analyser);analyser.connect(context.destination);
        const samples=new Float32Array(analyser.fftSize);
        function meter(){
          if(id!==generation||source!==next)return;
          analyser.getFloatTimeDomainData(samples);
          showMicLevel(Math.sqrt(samples.reduce((sum,v)=>sum+v*v,0)/samples.length));
          requestAnimationFrame(meter);
        }
        next.onended=()=>{next.disconnect();analyser.disconnect();if(source===next){source=null;done();}};
        source=next;
        // Measure the first voiced sample on the output clock, not the time
        // the request returned or the time playback was queued.
        const channel=buffer.getChannelData?.(0);
        const first=channel?.findIndex(x=>Math.abs(x)>.01)??-1;
        const at=context.currentTime;
        next.start();meter();
        if(first>=0){
          const onset=at+first/buffer.sampleRate/(local?rate/1.05:1);
          const observe=()=>{
            if(id!==generation||source!==next)return;
            const stamp=context.getOutputTimestamp?.();
            if(stamp?.performanceTime>0&&stamp.contextTime>=onset){
              started(stamp.performanceTime-(stamp.contextTime-onset)*1000,'output clock');
            }else if(context.currentTime>onset+.35){
              started(performance.now()+(onset-context.currentTime+(context.outputLatency||0))*1000,'render estimate');
            }else requestAnimationFrame(observe);
          };
          requestAnimationFrame(observe);
        }
      }
      const finish=()=>completeAudio(id);
      // Only split an exact server-rendered phrase. The amount, dates and
      // remaining words always come from this turn, never a predicted intent.
      const phrases={
        hi:['आपकी अगली ईएमआई','आपके लोन पर','कार्ड अस्थायी या स्थायी रूप से ब्लॉक करना है?','जी, धन्यवाद। इस कॉल का सारांश:'],
        en:['Your next EMI of','Your loan has','Should the debit card block be temporary or permanent?', "You're welcome. Here's a quick summary of this call:"],
        mix:['Aapki next EMI','Aapke loan par','Card ko temporary block karna hai ya permanent?', 'Shukriya. Is call ka summary:']
      }[code];
      const index=phrases?.findIndex(prefix=>text===prefix||text.startsWith(prefix+' '))??-1;
      if(index>=0){
        const tag=['emi','loan','duration','closing'][index];
        const tail=text.slice(phrases[index].length).trim();
        const lead=await fetch('/api/voice/phrase/'+code+'/'+tag,{signal})
          .then(r=>r.ok?r.arrayBuffer():null).then(b=>b&&context.decodeAudioData(b)).catch(()=>null);
        if(id!==generation)return;
        if(lead){
          const rest=tail?loadReply(tail).catch(()=>null):null;
          let release;
          const played=new Promise(resolve=>{release=resolve;});
          signal.addEventListener('abort',release,{once:true});
          startBuffer(lead,true,release);
          await played;
          signal.removeEventListener('abort',release);
          if(id!==generation)return;
          if(!rest){finish();return;}
          text=tail;
          const buffer=await rest;
          if(!buffer)throw Error('Reply unavailable');
          startBuffer(buffer,false,finish);
          return;
        }
      }
      // Otherwise synthesise the first sentence and the rest in parallel, and start speaking as soon as the first
      // sentence is ready (tests/first-sentence.cjs). With no audio for the sentence alone, play the reply whole.
      const parts=firstSentence(text);
      if(parts.length>1){
        const first=loadReply(parts[0]);   // requested first, so the opening audio is never queued behind the rest
        const rest=loadReply(parts[1]);
        rest.catch(()=>{});
        let head=null;
        try{head=await first;}catch(e){if(e.name==='AbortError')throw e;}
        if(id!==generation)return;
        if(head){
          let release;
          const played=new Promise(resolve=>{release=resolve;});
          signal.addEventListener('abort',release,{once:true});
          startBuffer(head,false,release);
          await played;
          signal.removeEventListener('abort',release);
          if(id!==generation)return;
          text=parts[1];   // a later failure falls back to speaking only what is left
          let tail=null;
          try{tail=await rest;}catch(e){if(e.name==='AbortError')return;}
          if(id!==generation)return;
          if(!tail){finish();return;}   // the rest failed: stop after what was said
          startBuffer(tail,false,finish);
          return;
        }
      }
      startBuffer(await loadReply(text),false,finish);
    }catch(e){if(id===generation && e.name!=='AbortError'){
      if(speech){const utterance=new SpeechSynthesisUtterance(text);utterance.lang=language;const voice=indianVoice(language);if(voice)utterance.voice=voice;utterance.onstart=started;utterance.rate=rate;utterance.onend=utterance.onerror=()=>completeAudio(id);speech.speak(utterance);}
      else {el('hint').textContent=ui().again;completeAudio(id);}
    }}
  }
  function completeAudio(id){
    if(id!==generation||phase!=='speaking')return;
    delivery(false);
    if(closing){void endCall();return;}
    if(call)interruptMonitor?.handoff();
    else releaseMonitor();
    interruptMonitor=null;
    setPhase(call?'ready':'idle');
    scheduleListening();
  }
  function play(text,language,rate,code=current(),endedAt){
    stopAudio();
    cancelMic();
    // Keep exact values in the transcript and use the caller's locale for speech.
    const dates=new Intl.DateTimeFormat(language,{day:'numeric',month:'long',year:'numeric',timeZone:'UTC'});
    const rupees=new Intl.NumberFormat('en-IN',{maximumFractionDigits:2});
    text=text.replace(/(ending(?: in)?|last four|अंतिम|आखिरी|ending with)\s+(\d{4})(?!\d)/giu,(_,label,digits)=>label+' '+digits.split('').join(' '));
    text=text.replace(/₹(\d+(?:,\d+)*(?:\.\d{1,2})?)/g,(_,v)=>'₹'+rupees.format(Number(v.replaceAll(',',''))))
      .replace(/\b\d{4}-\d{2}-\d{2}\b/g,value=>{
      const date=new Date(value);
      return Number.isNaN(date.getTime())?value:dates.format(date);
    }).replace(/••••\s*(\d{4})/g,(_,digits)=>digits.split('').join(' '));
    if(call)setPhase('speaking');
    const id=generation;
    if(call&&!closing&&!micUnavailable)interruptMonitor=LocalHindiMic.monitor(()=>{
      if(id===generation)interrupt();
    });
    let recorded=false;
    const started=(when,method='speech start event')=>{
      if(recorded||id!==generation||!Number.isFinite(endedAt))return;
      recorded=true;
      const end=Number.isFinite(when)?when:performance.now();
      if(end<endedAt)return;
      timing={call,start:endedAt,first:Math.round(end-endedAt)};
      JourneyStats.mark('audio',end-endedAt);
      performance.measure('swarsetu.voice.response',{start:endedAt,end,detail:{code,method}});
      if(['localhost','127.0.0.1'].includes(location.hostname)&&new URLSearchParams(location.search).has('voicecheck')){
        let readout=el('voicecheck');
        if(!readout){
          readout=document.createElement('output');readout.id='voicecheck';
          el('voice-status').parentElement.after(readout);
        }
        readout.textContent=pack().name+' · '+Math.round(end-endedAt)+' ms · '+method;
      }
      if(performance.getEntriesByName('swarsetu.voice.response').length>100)
        performance.clearMeasures('swarsetu.voice.response');
    };
    const fallback=()=>localPlayback(text,language,rate,id,code,started);
    // Use a matching installed Indian voice for the low-latency path only.
    const deviceVoice=indianVoice(language,true);
    if(deviceVoice&&(saving.checked||el('device-audio')?.checked)){
      const utterance=new SpeechSynthesisUtterance(text);
      utterance.voice=deviceVoice;
      utterance.lang=language;
      utterance.rate=rate;
      let handedOff=false;
      const rescue=()=>{
        if(handedOff||id!==generation)return;
        handedOff=true;
        speech.cancel();
        fallback();
      };
      const deadline=setTimeout(rescue,800);
      utterance.onstart=()=>{clearTimeout(deadline);if(!handedOff)started();};
      utterance.onend=()=>{clearTimeout(deadline);if(!handedOff)completeAudio(id);};
      utterance.onerror=()=>{clearTimeout(deadline);if(!handedOff){if(!recorded)rescue();else completeAudio(id);}};
      speech.speak(utterance);
      return;
    }
    CloudVoice.ready().then(c=>{
      if(id!==generation)return;
      if(!c.enabled){fallback();return;}
      CloudVoice.speak(c,text,language,started,fallback,()=>completeAudio(id),rate);
    }).catch(fallback);
  }
  const pace=document.createElement('select');
  pace.setAttribute('aria-label','Voice speed');
  pace.style.cssText='width:auto;min-height:44px;margin-inline:8px';
  for(const speed of ['1.25','0.91','0.78'])pace.add(new Option(speed+'×',speed));
  pace.value=localStorage.getItem('voiceSpeed')||'1.25';
  if(!pace.value)pace.value='1.25';
  function updateMode(){
    pace.disabled=Assistance.senior();
    pace.value=pace.disabled?'0.78':localStorage.getItem('voiceSpeed')||'1.25';
    if(!pace.value)pace.value='1.25';
    accessible();
  }
  updateMode();
  document.addEventListener('senior-change',updateMode);
  pace.onchange=()=>localStorage.setItem('voiceSpeed',pace.value);
  el('replay').after(pace);
  el('replay').onclick=()=>{if(lastReply)play(lastReply.text,lastReply.language,Number(pace.value),lastReply.code);};
  el('sample').disabled=false;
  el('testmic').disabled=false;

  el('sample').onclick=()=>{
    prepareAudio();
    const text=pack().sample || phrase('Namaste. Can you hear my voice clearly?', 'नमस्ते। क्या मेरी आवाज़ साफ़ सुनाई दे रही है?', 'नमस्ते। मेरी voice clear सुनाई दे रही है?');
    el('audio-result').textContent=text;
    play(text,locale(),Number(pace.value));
  };
  el('retry').onclick=async()=>{
    el('retry').disabled=true;
    try { await api('retry',{call,op:operation}); await refresh(); }
    catch(e){el('hint').textContent=ui().again;}
    finally{el('retry').disabled=false;}
  };
  function controls(active) {
    if(!active){subject='';suggest();lastReply=null;el('replay').disabled=true;el('retry').hidden=true;countdown(null);}
    document.querySelector('.audio-tools').hidden=active;
    setPhase(active?'ready':'idle');el('end').disabled=!active;
    el('words').disabled=!active;el('send').disabled=!active;
  }
  function renderStatus(s){
    const art=document.querySelector('.card-art b');
    if(art)art.textContent=s.target?[s.cardKind,'••••',s.target].filter(Boolean).join(' '):'••••   ••••   ••••';
    const label=s.operation&&s.state==='succeeded'?s.operationLabel:stateLabel(s.state,ui());
    operation=s.op;countdown(s.until);
    el('retry').hidden=!['expired','declined'].includes(s.state);
    el('state').textContent=[label,s.receipt,s.case].filter(Boolean).join(' · ');
    if(s.state!=='pending'){
      if(el('wallet-panel')&&!el('wallet-panel').hidden)el('wallet-close').click();
      inlineCard?.remove();inlineCard=null;return;}
    if(!inlineCard){
      inlineCard=document.createElement('article');
      inlineCard.className='inline-approval';
      inlineCard.innerHTML='<strong></strong><div class="masked"></div><time></time><a target="_blank" rel="noopener"></a>';
      el('log').append(inlineCard);
      el('log').scrollTop=el('log').scrollHeight;
    }
    if(inlineCard!==el('log').lastElementChild){el('log').append(inlineCard);el('log').scrollTop=el('log').scrollHeight;}
    inlineCard.querySelector('strong').textContent=[label,s.operationLabel].filter(Boolean).join(' · ');
    inlineCard.querySelector('.masked').textContent=(s.eligibleLast4||[]).map(d=>'•••• '+d).join(' / ');
    inlineCard.querySelector('time').textContent=el('clock').textContent;
    const link=inlineCard.querySelector('a');
    link.href='/bank#'+encodeURIComponent(call);
    link.onclick=e=>{
      if(!el('wallet-panel'))return;
      e.preventDefault();
      const panel=el('wallet-panel');
      panel.hidden=false;
      const frame=panel.querySelector('iframe');
      if(frame.src!==link.href)frame.src=link.href;
      frame.title=ui().review;
      const close=el('wallet-close');
      close.textContent='× '+LiveDesk.closeLabel(current());
      close.onclick=()=>{
        panel.hidden=true;
        frame.removeAttribute('src');
        (link.isConnected?link:el('words')).focus({preventScroll:true});
      };
      panel.onkeydown=event=>{if(event.key==='Escape')close.click();};
      close.focus({preventScroll:true});
      panel.scrollIntoView({block:'nearest',behavior:'smooth'});
    };
    Assistance.point(link);
    link.textContent=(s.requireOtp?pack().otpButton+' · ':'')+ui().review+' ↗';
  }
  function dashboard(s){
    const events=s.decisions||[];
    if(s.risks)showRisk(s.risks);
    const copy=SiteUI.get(current());
    el('audit-live').textContent=s.live?copy.live:copy.ended;
    const language=SWAR_LANGUAGES[s.lang]?.name||s.lang;
    el('audit-info').textContent=[language,s.requireMpin?copy.approve:s.otpPolicy?pack().otpButton:'OTP —',
      ({idle:ui().ready,pending:ui().pending,succeeded:ui().receipt,declined:ui().same,expired:ui().same,cancelled:ui().same})[s.state]||s.state,s.operationLabel,s.receipt].filter(Boolean).join(' · ');
    const list=el('audit-events');
    if(list.dataset.latest===String(events[0]?.id))return;
    list.dataset.latest=events[0]?.id;
    list.replaceChildren(...events.map(e=>{
      const item=document.createElement('li'), label=document.createElement('b'),meta=document.createElement('div');
      item.dataset.risk=e.risk;
      label.textContent=e.outcome;
      const time=new Date(e.at*1000).toLocaleTimeString([], {hour12:false});
      meta.textContent=[time,e.lang,e.intent.replaceAll('_',' '),e.risk].filter(Boolean).join(' · ');
      item.append(label,meta);
      if(e.source){const source=document.createElement('div');source.textContent=e.source;item.append(source);}
      return item;
    }));
    list.scrollTop=0;
  }
  async function refresh(){
    const id=call, epoch=++statusEpoch;if(!id||closing)return;
    const s=await api('status',{call:id,trace:true});if(closing||id!==call||epoch<statusApplied)return;
    statusApplied=epoch;dashboard(s);
    lastStatus=s;renderStatus(s);
    if(s.state==='pending'||(s.state==='succeeded'&&s.state!==lastState))receiptPanel(s);
    if(['declined','expired','cancelled'].includes(s.state)&&lastState==='pending'&&live.querySelector('[data-kind=pending]'))resetPanel();
    if(s.state!==lastState) {
      lastState=s.state;
      if (s.state === 'succeeded') {
        JourneyStats.count('approved');
        const digits = s.last4.split('').join(' ');
        const receipt = s.receipt.split('').join(' ');
        if(nextCard && s.last4===nextCard.last4 && s.operation==='atm off'){
          const command=nextCard.command;
          nextButton=document.createElement('button');
          nextButton.type='button';nextButton.textContent=command;
          nextButton.onclick=()=>{if(!busy)turn(command);};
          el('log').append(nextButton);
          nextCard=null;
        }
        if(s.operation){say(s.operationLabel+' · •••• '+s.last4+' · '+ui().receipt+' '+s.receipt);return;}
        say(pack().confirmed?.replace('{digits}',digits).replace('{receipt}',receipt) || phrase(
          'Your card ending in '+digits+' is now blocked. Your receipt number is '+receipt+'. Would you like help getting a replacement?',
          digits+' वाला आपका कार्ड अब ब्लॉक हो गया है। आपकी रसीद का नंबर है '+receipt+'। क्या मैं नया कार्ड लेने का तरीका बताऊँ?',
          'आपका card ending '+digits+' अब block हो गया है। आपका receipt number है '+receipt+'। क्या मैं replacement के steps बताऊँ?'));
      }
      if (s.state === 'declined' || s.state === 'expired') {
        say(pack().unchanged || phrase('Your card status is unchanged. If you would like to try again, I can start a fresh request.',
          'आपके कार्ड की स्थिति पहले जैसी है। आप चाहें तो मैं नया अनुरोध शुरू कर सकती हूँ।',
          'आपका card status पहले जैसा है। आप चाहें तो मैं नई request शुरू कर सकती हूँ।'));
      }
    }
  }
  const resumeKey='swarsetu-read-topic';
  const recover=document.createElement('button');
  recover.type='button';
  const resumeLabel=()=>'↻ '+({
    en:'Resume topic',hi:'पिछली बात जारी रखें',mix:'Pichli baat jaari rakhein',
    gu:'વાત ચાલુ રાખો',mr:'पुढे सुरू ठेवा',ta:'தொடரவும்',te:'కొనసాగించండి',
    kn:'ಮುಂದುವರಿಸಿ',ml:'തുടരുക',bn:'চালিয়ে যান',pa:'ਜਾਰੀ ਰੱਖੋ',as:'অব্যাহত ৰাখক',or:'ଜାରି ରଖନ୍ତୁ'
  }[current()]||'Resume topic');
  recover.textContent=resumeLabel();
  select.addEventListener('change',()=>{recover.textContent=resumeLabel();});
  const expires=Number(sessionStorage.getItem(resumeKey+'-expires'))||0;
  recover.hidden=!sessionStorage.getItem(resumeKey)||expires<=Date.now();
  if(!recover.hidden)setTimeout(()=>recover.hidden=true,Math.min(900000,expires-Date.now()));
  recover.onclick=()=>startCall(sessionStorage.getItem(resumeKey));
  el('start').after(recover);
  if(!recover.hidden&&!guidedQuestion())Assistance.point(recover);
  function logResume(){
    const line=document.createElement('p');
    line.className='source';
    line.textContent='✓ '+resumeLabel();
    el('log').append(line);
  }
  const feedback=document.createElement('div');
  el('audit-info').after(feedback);
  function reviewIntent(id){
    feedback.replaceChildren('Did I understand your request? ');
    for(const matched of [true,false]){
      const button=document.createElement('button');button.type='button';button.className='light';
      button.textContent=matched?'Yes':'No';
      button.onclick=async()=>{
        feedback.replaceChildren();
        try{await api('assessment',{call:id,matched});}catch{feedback.textContent=ui().again;}
      };
      feedback.append(button);
    }
  }
  const risk=document.createElement('p');
  risk.setAttribute('role','status');
  el('audit-info').after(risk);
  function showRisk(reasons){
    risk.hidden=!reasons.length;
    risk.style.cssText='padding:12px;border-left:4px solid #e28235;background:#e2823518;border-radius:8px';
    risk.textContent=(reasons.length>1?'High risk · ':'Caution · ')+[...new Set(reasons)].join(' / ');
  }
  showRisk([]);
  const tools=document.createElement('div'),saving=document.createElement('input'),low=document.createElement('label');
  tools.style.cssText='display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:12px 0';
  saving.type='checkbox';saving.style.cssText='width:18px;height:18px;vertical-align:middle';
  saving.checked=(localStorage.getItem('saveData')??String(!!navigator.connection?.saveData))==='true';
  saving.onchange=()=>localStorage.setItem('saveData',saving.checked);
  low.style.cssText='display:inline-flex;align-items:center;gap:8px;width:auto;margin:0';low.append(saving,' Data saver');
  low.title='Prefer browser recognition and installed voices. Changes take effect on the next turn.';
  const dial=document.createElement('button'),pair=document.createElement('div');
  dial.type='button';dial.hidden=true;dial.textContent='Dial by phone';
  dial.onclick=()=>{if(dial.dataset.direct)location.href='tel:'+dial.dataset.direct;else startCall(null,null,true);};
  const checkDial=()=>{dial.hidden=!tools.dataset.phone||!!call||!['en','hi','mix'].includes(select.value);};
  select.addEventListener('change',checkDial);
  api('dial',{}).then(s=>{if(s.available)tools.dataset.phone='1';if(s.direct){dial.dataset.direct=s.direct;dial.textContent='Call '+s.direct;}checkDial();}).catch(()=>{});
  const insights=document.createElement('details'),title=document.createElement('summary'),body=document.createElement('div');
  insights.style.cssText='margin:12px 0;max-width:100%;overflow-wrap:anywhere';
  title.textContent='Your financial insights';title.style.cssText='cursor:pointer;font-weight:650;padding:10px 0';
  insights.append(title,body);
  let revision=0;
  insights.ontoggle=async()=>{
    const id=++revision;body.replaceChildren();if(!insights.open)return;
    body.textContent=ui().processing;
    try{
      const r=await api('insights',{});if(id!==revision)return;
      body.textContent='As of '+r.asOf+' · Recorded debits only, up to 1,000 per account in 120 days. Categories and patterns are estimates.';
      if(!r.items.length)body.append(' No supported insights yet.');
      for(const [label,value] of r.items){
        const cell=document.createElement('div'),name=document.createElement('small'),amount=document.createElement('strong');
        cell.style.cssText='padding:14px 16px;border:1px solid #cb863f55;border-radius:16px;background:#cb863f0d;display:grid;gap:6px;margin:8px 0';
        name.textContent=label;amount.textContent=value;cell.append(name,amount);body.append(cell);
      }
    }catch{if(id===revision)body.textContent=ui().again;}
  };
  tools.append(low,dial);el('audit-panel').before(tools,pair,insights);
  window.addEventListener('online',()=>{if(call&&!phoneMode&&!busy&&phase==='ready'){micUnavailable=false;speechRetries=0;cloudPauseUntil=0;scheduleListening(100);}});
  async function startCall(resume,question,phone=false){
    try{
      if(call||phase==='waiting')return;
      cancelMic();stopAudio();micUnavailable=false;speechRetries=0;prepareAudio();CloudVoice.ready().catch(()=>{});setPhase('waiting');const requested=select.value;if(requested==='auto')detected='en';const s=await api('start',{resume,lang:requested,auto:requested==='auto'});call=s.call;handoff=null;recover.hidden=true;sessionStorage.removeItem(resumeKey);

      document.querySelector('a.link').href='/bank#'+encodeURIComponent(call);
      el('audit-events').replaceChildren();el('audit-info').textContent=ui().processing;
      el('log').replaceChildren();inlineCard=null;lastStatus=null;lastState='idle';
      JourneyStats.start();subject='';suggest();Assistance.point(null);controls(true);
      el('mic-name').textContent=ui().you;
      audioDesk?.begin();
      resetPanel();lastExport=null;exportBox.replaceChildren();phoneMode=phone;checkDial();pair.replaceChildren();showRisk([]);
      if(phone){
        if(!s.phoneNumber||!s.phoneCode){await endCall();el('hint').textContent=ui().again;return;}
        const link=document.createElement('a');
        link.href='tel:'+s.phoneNumber;link.textContent='Call '+s.phoneNumber;
        pair.append(link,' · Enter '+s.phoneCode+' on the keypad within five minutes. Keep this page open for approvals.');
        const id=call;
        setTimeout(()=>{if(call===id)pair.replaceChildren();},300000);
        let checking=false;
        timer=setInterval(async()=>{
          if(checking||call!==id)return;
          checking=true;
          try{await refresh();if(call===id&&lastStatus?.live===false)await endCall();}
          catch{el('hint').textContent=ui().again;}finally{checking=false;}
        },3000);
        return;
      }
      if(s.resumed)logResume();
      if(question&&requested===select.value)await turn(question);
      else if(requested===select.value)say(s.greeting);else scheduleListening();
      el('hint').textContent='';
      let polling=false;
      timer=setInterval(async()=>{
        if(busy||polling||(!awaitingAgent&&lastStatus?.state!=='pending'))return;
        polling=true;
        try{if(lastStatus?.state==="pending")await refresh();else if(awaitingAgent)await pollAgent(call);}catch{el('hint').textContent=ui().again;}finally{polling=false;}
      },1200);
      await refresh();
    } catch(e){el('hint').textContent=ui().again;if(!call)controls(false);}
  };
  async function turn(text,confidence,endedAt) {
    const privateValue=/(?:\d[ -]?){6,}|(?:otp|cvv|mpin|pin|password|पासवर्ड|ओटीपी|पिन)\s*(?:(?:is|hai|है|[:=])\s*\S+|\d{3,})/iu.test(text);
    if(privateValue)text='[sensitive utterance withheld]';
    if(!text.trim()||!call||busy||phoneMode)return;feedback.replaceChildren();busy=true;const id=call;cancelMic();stopAudio();setPhase('waiting');line('Caller',text);
    const requested=select.value;
    const chosen=requested==='auto'?{auto:true}:{lang:requested};
    const sentAt=performance.now();
    try{const r=await api('turn',{call:id,text,confidence,...chosen});if(id!==call||requested!==select.value)return;
      JourneyStats.turn(r,performance.now()-sentAt);
      if(!r.replayed)resetPanel();
      if(requested==='auto'&&r.lang)JourneyStats.language(r.lang);
      if(!r.end&&!r.reauth)reviewIntent(id);
      if(r.risk)showRisk(r.risk.high?[r.risk.reason,r.risk.reason]:[r.risk.reason]);
      if(r.reauth){
        feedback.replaceChildren();
        const link=document.createElement('a');link.href='/account';link.textContent='Repeated fraud warnings · Sign in again';
        pair.replaceChildren(link);micUnavailable=true;clearInterval(timer);
        say(r.text,endedAt);return;
      }
      subject=r.topics?.includes('loan')?'loan':r.intent;suggest();
      if(r.intent==='language'&&SWAR_LANGUAGES[r.lang]){
        select.value=r.lang;
        localize();
      }else if(select.value==='auto'&&SWAR_LANGUAGES[r.lang]&&r.lang!==detected){
        detected=r.lang;  // The server detected the caller's language; speak and listen in it.
        localize();
      }
      sessionStorage.removeItem(resumeKey);
      if(['balance','transactions','loan','fd','credit'].includes(r.intent)){
        sessionStorage.setItem(resumeKey,call);
        sessionStorage.setItem(resumeKey+'-expires',String(Date.now()+900000));
      }
      nextButton?.remove();
      if(r.nextSetting==='pos off'&&r.proposal?.operation==='atm off')nextCard={last4:r.proposal.last4,command:r.nextCommand};
      else if(!['approval','approval_wait'].includes(r.intent))nextCard=null;
      awaitingAgent=awaitingAgent||!!r.case;
      if(r.panels?.length){
        LiveDesk.draw(live,r.panels,current(),command=>{
          if(!busy&&call===id&&!closing)turn(command);
        },r.source);
        for(const btn of live.querySelectorAll('button'))btn.disabled=true;
      }
      if(r.end===true){
        // The final playback owns the call until its completion callback.
        closing=true;
        select.disabled=el('words').disabled=el('send').disabled=true;
        clearInterval(timer);
        say(r.text,endedAt);
        el('replay').disabled=true;
        return;
      }
      say(r.text,endedAt,r.slowReplay);if(r.handoff)handoffCard(r.handoff,r.case);if(r.source){
      const citation=document.createElement(r.url?'a':'span');
      if(r.url)citation.href=r.url;citation.textContent=r.source;citation.target='_blank';citation.rel='noopener noreferrer';
      const sourceLine=document.createElement('p');sourceLine.className='source';sourceLine.append(citation);el('log').append(sourceLine);
      el('log').scrollTop=el('log').scrollHeight;
    }await refresh();}
    catch(e){el('hint').textContent=ui().again;}finally{if(call===id&&!closing){busy=false;for(const btn of live.querySelectorAll('button'))btn.disabled=false;renderPrimary();if(phase==='waiting')setPhase('ready');scheduleListening();}}
  }
  el('turn').onsubmit=e=>{e.preventDefault();if(busy)return;turn(el('words').value);el('words').value='';};
  el('start').onclick=()=>startCall();
  el('testmic').onclick=()=>listen(true);
  async function listen(test) {
    if(recognition||phase==='waiting'||busy||(!test&&!call))return;
    const epoch=++micEpoch, id=call, target=el(test?'audio-result':'hint');
    const stillActive=()=>epoch===micEpoch && call===id;
    const draft=text=>{
      if(!stillActive()||test)return;
      el('live-draft').textContent=/\p{N}|otp|pin|cvv|password|ओटीपी|पासवर्ड|पिन/iu.test(text)?'•••':text;
    };
    const finish=()=>{
      draft('');
      if(!stillActive())return;
      recognition=null;
      setPhase(call?'ready':'idle');
      if(!test)scheduleListening(saving.checked?850:550);
    };
    const failed=reason=>{
      if(!stillActive())return;
      if(reason!=='no-speech'){
        if(!test&&reason!=='not-allowed'&&reason!=='service-not-allowed'&&speechRetries<2){
          speechRetries++;cloudPauseUntil=saving.checked&&speechRetries===1?0:Date.now()+15000;target.textContent=ui().again;
          recognition=null;setPhase('ready');scheduleListening(450*speechRetries);return;
        }
        micUnavailable=true;
        clearTimeout(restartTimer);
        target.textContent=ui().again;
      }
    };
    const heard=(text,confidence,endedAt)=>{
      if(!stillActive()||!/[\p{L}\p{N}]/u.test(text))return;
      text=LocalHindiMic.transcript(text,select.value);
      if(!text){failed('unavailable');return;}
      speechRetries=0;target.textContent=test?text:'';
      if(!test)turn(text,confidence,endedAt);
    };
    setPhase('waiting');
    try {
      const config=saving.checked&&Recognition&&speechRetries===0?{}:await CloudVoice.ready();
      if(!stillActive())return;
      if((config.sarvamAsr??config.sarvam)&&Date.now()>=cloudPauseUntil){
        recognition=LocalHindiMic.listen(heard,failed,finish,select.value,showMicLevel,test?null:draft,true,config.groqSpeech,saving.checked);
        setPhase('listen');return;
      }
      if(config.enabled&&(!Recognition||Date.now()>=cloudPauseUntil)){
        recognition=CloudVoice.listen(config,locale(),draft,heard,failed,finish);
        setPhase('listen');if(test)target.textContent=ui().listen;return;
      }
      if(config.groqSpeech&&Date.now()>=cloudPauseUntil){
        recognition=LocalHindiMic.listen(heard,failed,finish,current(),showMicLevel,test?null:draft,false,false,saving.checked);
        setPhase('listen');return;
      }
      if(config.localHindi&&['hi','mix'].includes(current())&&Date.now()>=cloudPauseUntil){
        recognition=LocalHindiMic.listen(heard,failed,finish,null,showMicLevel);
        setPhase('listen');return;
      }
    }catch{}
    if(!stillActive())return;
    if(!Recognition){failed('unavailable');finish();return;}
    const r=new Recognition();
    recognition=r;r.lang=locale();r.continuous=true;r.interimResults=true;
    let silence,words='',confidence,speechEnd;
    r.onspeechstart=()=>{clearTimeout(silence);speechEnd=undefined;};
    r.onspeechend=()=>{speechEnd=performance.now();};
    r.onresult=e=>{
      if(!stillActive())return;
      clearTimeout(silence);
      let partial='';
      words='';confidence=undefined;
      for(let i=0;i<e.results.length;i++){
        const result=e.results[i],best=result[0];
        if(result.isFinal){
          words+=' '+best.transcript;
          if(best.confidence>0)confidence=Math.min(confidence??1,best.confidence);
        }else partial+=best.transcript;
      }
      draft(LocalHindiMic.transcript((words+' '+partial).trim(),select.value));
      if(!partial&&words.trim())silence=setTimeout(()=>{if(stillActive())r.stop();},LocalHindiMic.finalDelay(words,confidence,1500));
    };
    r.onerror=e=>{words='';clearTimeout(silence);failed(e.error);};
    r.onend=()=>{
      clearTimeout(silence);
      if(words&&stillActive())heard(words.trim(),confidence,speechEnd);
      finish();
    };
    try{r.start();setPhase('listen');if(test)target.textContent=ui().listen;}catch{failed('unavailable');finish();}
  }
  el('end').onclick=endCall;
  async function endCall(){
    resetPanel();feedback.replaceChildren();phoneMode=false;pair.replaceChildren();queueMicrotask(checkDial);
    awaitingAgent=false;hangup?.();join.hidden=true;
    closing=false;select.disabled=false;
    const id=call;if(!id)return;
    el('wallet-close')?.click();
    audioDesk?.stop();
    nextCard=null;nextButton?.remove();sessionStorage.removeItem(resumeKey);call=null;clearInterval(timer);cancelMic();stopAudio();busy=false;
    controls(false);lastStatus=null;inlineCard?.remove();inlineCard=null;
    el('state').textContent=ui().ready;el('hint').textContent='';
    document.querySelector('a.link').href='/bank';
    try{const ended=await api('end',{call:id,trace:true});if(!call){lastExport=id;exportBox.replaceChildren();LiveDesk.summary(exportBox,id,current(),api);dashboard(ended);if(ended.recap)line("Assistant",ended.recap.title+" · "+ended.recap.topics.join(" · "));}}catch{if(!call)el('hint').textContent=ui().again;}
  };
  el('new-chat').onclick=async()=>{
    if(busy)return;
    el('new-chat').disabled=true;
    try{
      if(call){await el('end').onclick();if(call)return;}
      await startCall();
      el('words').focus();
    }finally{el('new-chat').disabled=false;}
  };
  window.addEventListener('pagehide',()=>{audioDesk?.stop();cancelMic();stopAudio();clearInterval(timer);if(call)fetch('/api/end',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({call}),keepalive:true}).catch(()=>{});});
}
function bankApp(){
  let session,op,selected,signature,grant,revision=0,grantTimer;
  if(window.parent!==window && location.hash)document.body.classList.add('wallet-embedded');
  const verifyButton=el('verify-action');
  const phone=el('registered-phone');
  function invalidate(){
    revision++;
    clearTimeout(grantTimer);
    grant=null;
    el('approve').disabled=true;
    verifyButton.disabled=!selected;
  }
  phone.oninput=invalidate;
  verifyButton.onclick=async()=>{
    const number=phone.value.trim().replace(/^(?=[6-9][0-9]{9}$)/,'+91');
    if(!/^\+91[6-9][0-9]{9}$/.test(number)){
      phone.focus();el('notice').textContent='+91 · '+walletUI().again;return;
    }
    invalidate();
    const version=revision, fields={session,op,card:selected,phone:number};
    verifyButton.disabled=true;
    el('notice').textContent='';
    try{
      const config=await api('mobile/wallet/send',fields);
      if(version!==revision)return;
      const proof=await smsWidget(config,number);
      if(version!==revision)return;
      const verified=await api('mobile/wallet/verify',{...fields,proof});
      if(version!==revision||!verified.grant)return;
      grant=verified.grant;
      el('approve').disabled=false;
      el('notice').textContent='✓ SMS · •••• '+selected;
      el('approve').focus();
      grantTimer=setTimeout(()=>{invalidate();el('notice').textContent=walletUI().again;},120000);
    }catch{
      if(version===revision){invalidate();el('notice').textContent=walletUI().again;}
    }
  };
  const walletPack=()=>SWAR_LANGUAGES[el('site-language').value];
  const walletUI=()=>walletPack().ui;
  function labels(){
    el('login').querySelector('button').textContent=walletUI().review;
    document.querySelector('main .intro p').textContent=walletPack().approval||walletUI().review;
    document.querySelector('#wallet h2').textContent=walletPack().cardApproval;
  }
  labels();el('site-language').addEventListener('change',()=>{labels();signature=null;if(session)refresh().catch(()=>el('notice').textContent=walletUI().again);});
  async function refresh(){
    const w=await api('wallet',{session});
    const language=walletPack();
    el('approve').textContent=w.operationLabel||language.approve || 'Approve block';
    el('decline').textContent=language.decline || 'Decline';
    countdown(w.until);
    const next=JSON.stringify(w);if(next===signature)return;signature=next;op=w.op;selected=null;
    el('cards').replaceChildren();const pending=Boolean(w.live&&w.state==='pending');
    invalidate();
    el('mpin-field').hidden=!pending||!(w.requireMpin||w.needMpin);
    el('approval-mpin').value='';
    el('security').hidden=!pending||!w.requireOtp;
    el('otp-instructions').textContent=w.bound?language.otpNotice:'';
    el('otp-fields').hidden=!w.bound;
    el('enroll-phone').hidden=!!w.bound;
    el('enroll-phone').textContent=language.otpEnroll+' ↗';
    el('enroll-phone').href=w.sharedDemo?'/account':'/';
    verifyButton.textContent=language.otpButton;
    el('decline').disabled=!pending;
    el('review').textContent=w.operation?[w.operationLabel,'•••• '+w.target,w.receipt].filter(Boolean).join(' · '):w.receipt?(language.ui.blocked+' · •••• '+w.last4+' · '+language.ui.receipt+' '+w.receipt):pending?(language.approval||language.ui.review):stateLabel(w.state,language.ui);
    for(const card of w.cards){
      const label=document.createElement('label'),radio=document.createElement('input');radio.type='radio';radio.name='card';radio.disabled=!pending||!!card.blocked;
      label.append(radio,document.createTextNode(' •••• '+card.last4+' · '+(card.blocked?language.ui.blocked:language.ui.active)));el('cards').append(label);
      radio.onchange=()=>{selected=card.last4;invalidate();el('notice').textContent='';el('approve').disabled=!!w.requireOtp;el('review').textContent=w.operation?w.operationLabel+' · •••• '+selected:language.approve?language.approve+' · •••• '+selected+'?':'Approve blocking debit card ending '+selected+'?';};
    }
  }
  el('login').onsubmit=async e=>{e.preventDefault();try{
    const r=await api('wallet-open',{call:decodeURIComponent(location.hash.slice(1))});session=r.session;
    el('login').hidden=true;el('wallet').hidden=false;el('notice').textContent='';await refresh();
    setInterval(()=>refresh().catch(e=>el('notice').textContent=walletUI().again),1000);
  }catch(e){el('notice').textContent=walletUI().again;}};
  for(const action of ['approve','decline'])el(action).onclick=async()=>{
    el('approve').disabled=el('decline').disabled=true;
    try{const result=await api(action,{session,op,card:selected,grant,mpin:action==='approve'?el('approval-mpin').value:undefined});el('notice').textContent=result.operation|| (action==='approve'?walletUI().blocked:walletUI().same);}
    catch(e){el('notice').textContent=e.message||walletUI().again;}
    signature=null;await refresh();
  };
}
