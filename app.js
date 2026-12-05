const el = id => document.getElementById(id);
async function api(path, data) {
  const response = await fetch('/api/' + path, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const value = await response.json();
  if(response.status===403 && !location.pathname.startsWith('/account')){location.replace('/account');throw Error('Sign in first.');}
  if (!response.ok) throw Error(value.error || 'Request failed');
  return value;
}
if (el('start')) callDesk(); else bankApp();
function countdown(until) {
  const seconds = Math.max(0, Math.ceil(until - Date.now()/1000));
  el('clock').textContent = until ? 'Approval expires in '+Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0') : '';
}
function callDesk() {
  let lastReply, operation;
  let call, timer, recognition, lastState, busy=false;
  const speech = window.speechSynthesis;
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const select=el('lang');
  select.replaceChildren(...Object.entries(SWAR_LANGUAGES).map(([id,p])=>new Option(p.name,id)));
  select.value=localStorage.getItem('swarsetu-call-language') || 'mix';
  if(!select.value)select.value='mix';
  const pack=()=>SWAR_LANGUAGES[select.value];
  const locale=()=>pack().locale;
  const originals=new Map();
  function localize(){
    for(const id of ['start','mic','end','replay','send','bank','retry']){
      const node=id==='bank'?document.querySelector('a.link'):el(id);
      if(!originals.has(id))originals.set(id,node.textContent);
      node.textContent=pack()[id] || originals.get(id);
    }
    el('words').placeholder=pack().placeholder || 'Type a message';
    el('new-chat').textContent='＋ '+pack().newChat;
    document.querySelector('.chat-actions a').textContent=pack().history+' ↗';
    el('log').lang=locale();
    localStorage.setItem('swarsetu-call-language',select.value);
  }
  localize();select.addEventListener('change',localize);
  const phrase = (english, hindi, mixed) => ({en:english, hi:hindi, mix:mixed})[el('lang').value];
  function line(who,text) {
    const p=document.createElement('p'), label=document.createElement('strong');
    p.className=who==='Caller'?'caller':who==='Assistant'?'assistant':'source';label.textContent=who==='Assistant'?'SwarSetu':who; p.append(label,document.createTextNode(text));el('log').append(p);el('log').scrollTop=el('log').scrollHeight;
  }
  function say(text) {
    line('Assistant',text);
    lastReply = {text, language:locale(),code:el('lang').value};
    el('replay').disabled = false;
    play(text, locale(), 0.91);
  }
  let context, source, pending, generation=0;
  function stopAudio(){
    generation++;CloudVoice.stop();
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
  async function localPlayback(text,language,rate,id,code){
    if(id!==generation)return;
    try{
      prepareAudio();
      if(!context)throw Error('Audio playback is unavailable in this browser.');
      pending=new AbortController();
      const body=JSON.stringify({text,language,rate,code});
      const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(body))),n=>n.toString(16).padStart(2,'0')).join('');
      let cache;
      try{cache=await caches.open('swarsetu-public-audio-v1');}catch{}
      const key='/offline-audio/'+hash;
      let response=await cache?.match(key);
      if(!response){
        response=await fetch('/api/speech',{method:'POST',headers:{'Content-Type':'application/json'},body,signal:pending.signal});
        if(!response.ok)throw Error('Recording unavailable.');
        if(cache&&response.headers.get('X-SwarSetu-Public-Audio')==='1')await cache.put(key,response.clone()).catch(()=>{});
      }
      const buffer=await context.decodeAudioData(await response.arrayBuffer());
      if(id!==generation)return;
      if(context.state!=='running')throw Error('Tap Replay or Play sample to enable sound.');
      const next=context.createBufferSource();next.buffer=buffer;next.connect(context.destination);
      next.onended=()=>{next.disconnect();if(source===next)source=null;};
      source=next;next.start();
    }catch(e){if(id===generation && e.name!=='AbortError'){
      if(speech){const utterance=new SpeechSynthesisUtterance(text);utterance.lang=language;utterance.rate=rate;speech.speak(utterance);}
      else el('hint').textContent=e.message;
    }}
  }
  function play(text,language,rate,code=el('lang').value){
    stopAudio();
    const id=generation;
    const started=performance.now();
    const fallback=()=>localPlayback(text,language,rate,id,code);
    CloudVoice.ready().then(c=>{
      if(id!==generation)return;
      if(!c.enabled||rate===0.78){fallback();return;}
      CloudVoice.speak(c,text,language,()=>{el('latency').textContent+=' · Audio '+Math.round(performance.now()-started)+' ms';},fallback);
    }).catch(fallback);
  }
  el('replay').onclick=()=>{if(lastReply)play(lastReply.text,lastReply.language,0.78,lastReply.code);};
  el('sample').disabled=false;
  el('testmic').disabled=false;
  if (!Recognition) el('audio-result').textContent='Some audio features are unavailable in this browser.';
  el('sample').onclick=()=>{
    prepareAudio();
    const text=pack().sample || phrase('Namaste. Can you hear my voice clearly?', 'नमस्ते। क्या मेरी आवाज़ साफ़ सुनाई दे रही है?', 'नमस्ते। मेरी voice clear सुनाई दे रही है?');
    el('audio-result').textContent=text;
    play(text,locale(),0.91);
  };
  el('retry').onclick=async()=>{
    el('retry').disabled=true;
    try { await api('retry',{call,op:operation}); await refresh(); }
    catch(e){el('hint').textContent=e.message;}
    finally{el('retry').disabled=false;}
  };
  function controls(active) {
    if(!active){lastReply=null;el('replay').disabled=true;el('retry').hidden=true;countdown(null);}
    el('start').disabled=active;el('end').disabled=!active;el('mic').disabled=!active;
    el('words').disabled=!active;el('send').disabled=!active;
  }
  async function refresh() {
    const id=call;if(!id)return;
    const s=await api('status',{call:id});if(id!==call)return;
    operation=s.op;countdown(s.until);el('retry').hidden=!['expired','declined'].includes(s.state);
    el('state').textContent=s.state+(s.receipt?' · Receipt '+s.receipt:'')+(s.case?' · '+s.case:'');
    if(s.state!==lastState) {
      lastState=s.state;
      if (s.state === 'succeeded') {
        const digits = s.last4.split('').join(' ');
        const receipt = s.receipt.split('').join(' ');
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
  el('start').onclick=async()=>{
    try{
      prepareAudio();el('start').disabled=true;const s=await api('start',{lang:el('lang').value});call=s.call;
      const dial=el('dial-info');
      dial.hidden=true;

      document.querySelector('a.link').href='/bank#'+encodeURIComponent(call);
      el('log').replaceChildren();lastState='idle';
      controls(true);
      say(s.greeting);
      el('hint').textContent=Recognition?'Press Speak for each turn. Press again to finish.':'This browser has no speech recognition. Type your turn or open this URL in Chrome.';
      await refresh();timer=setInterval(()=>refresh().catch(e=>el('hint').textContent=e.message),900);
    } catch(e){el('hint').textContent=e.message;if(!call)controls(false);}
  };
  async function turn(text) {
    if(!text.trim()||!call||busy)return;busy=true;const id=call;stopAudio();line('Caller',text);
    const started=performance.now();
    try{const r=await api('turn',{call:id,text,lang:el('lang').value});if(id!==call)return;el('latency').textContent='Reply: '+Math.round(performance.now()-started)+' ms';say(r.text);if(r.source && r.url){
      const citation=document.createElement('a');
      citation.href=r.url;citation.textContent=r.source;citation.target='_blank';citation.rel='noopener noreferrer';
      const sourceLine=document.createElement('p');sourceLine.className='source';sourceLine.append(citation);el('log').append(sourceLine);
      el('log').scrollTop=el('log').scrollHeight;
    }await refresh();}
    catch(e){el('hint').textContent=e.message;}finally{busy=false;}
  }
  el('turn').onsubmit=e=>{e.preventDefault();if(busy)return;turn(el('words').value);el('words').value='';};
  el('mic').onclick=()=>listen(false);
  el('testmic').onclick=()=>listen(true);
  async function listen(test) {
    if(recognition){recognition.stop();return;}
    stopAudio();
    const initiated=performance.now(), target=el(test?'audio-result':'hint');
    try {
      const config=await CloudVoice.ready();
      if(config.enabled){
        recognition=CloudVoice.listen(config,locale(),t=>target.textContent=t,t=>{
          el('latency').textContent='Recognition: '+Math.round(performance.now()-initiated)+' ms';
          if(test)target.textContent='Heard: '+t;else turn(t);
        },e=>target.textContent=e,()=>{recognition=null;});
        return;
      }
    } catch(e){target.textContent=e.message;}
    if(!Recognition){target.textContent='Speech input unavailable. Type your turn.';return;}
    const r=new Recognition();recognition=r;r.lang=locale();r.interimResults=false;
    const result=el(test?'audio-result':'hint');
    const button=el(test?'testmic':'mic');
    r.onresult=e=>{const text=e.results[0][0].transcript;if(test)result.textContent='Heard: '+text;else turn(text);};
    r.onerror=e=>result.textContent='Microphone: '+e.error+'. You can type this turn.';
    r.onend=()=>{recognition=null;button.textContent=test?(pack().testLabel || 'Test microphone'):(pack().mic || 'Speak');};
    try{r.start();button.textContent='Finish speaking';if(test)result.textContent='Listening…';}catch(e){r.onend();result.textContent=e.message;}
  };
  el('end').onclick=async()=>{
    try{recognition?.abort();await api('end',{call});clearInterval(timer);call=null;stopAudio();controls(false);el('state').textContent='Call ended';document.querySelector('a.link').href='/bank';}
    catch(e){el('hint').textContent=e.message;}
  };
  el('new-chat').onclick=async()=>{
    if(busy)return;
    el('new-chat').disabled=true;
    try{
      if(call){await el('end').onclick();if(call)return;}
      await el('start').onclick();
      el('words').focus();
    }finally{el('new-chat').disabled=false;}
  };
  window.addEventListener('pagehide',()=>{if(call)fetch('/api/end',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({call}),keepalive:true}).catch(()=>{});});
}
function bankApp(){
  let session,op,selected,signature;
  async function refresh(){
    const w=await api('wallet',{session});
    const language=SWAR_LANGUAGES[w.lang];
    el('approve').textContent=language.approve || 'Approve block';
    el('decline').textContent=language.decline || 'Decline';
    countdown(w.until);
    const next=JSON.stringify(w);if(next===signature)return;signature=next;op=w.op;selected=null;
    el('cards').replaceChildren();const pending=Boolean(w.live&&w.state==='pending');
    el('approve').disabled=true;el('decline').disabled=!pending;
    el('review').textContent=w.receipt?(language.confirmed?.replace('{digits}',w.last4).replace('{receipt}',w.receipt)||'Block receipt '+w.receipt):pending?(language.approval||'Select the lost card to review your approval.'):'Request status: '+w.state;
    for(const card of w.cards){
      const label=document.createElement('label'),radio=document.createElement('input');radio.type='radio';radio.name='card';radio.disabled=!pending||!!card.blocked;
      label.append(radio,document.createTextNode(' Debit •••• '+card.last4+' · '+(card.blocked?'Blocked':'Active')));el('cards').append(label);
      radio.onchange=()=>{selected=card.last4;el('approve').disabled=false;el('review').textContent=language.approve?language.approve+' · •••• '+selected+'?':'Approve blocking debit card ending '+selected+'?';};
    }
  }
  el('login').onsubmit=async e=>{e.preventDefault();try{
    const r=await api('wallet-open',{call:decodeURIComponent(location.hash.slice(1))});session=r.session;
    el('login').hidden=true;el('wallet').hidden=false;el('notice').textContent='Signed in to your demo wallet.';await refresh();
    setInterval(()=>refresh().catch(e=>el('notice').textContent=e.message),1000);
  }catch(e){el('notice').textContent=e.message;}};
  for(const action of ['approve','decline'])el(action).onclick=async()=>{
    el('approve').disabled=el('decline').disabled=true;
    try{await api(action,{session,op,card:selected});el('notice').textContent=action==='approve'?'Block confirmed.':'Request declined.';}
    catch(e){el('notice').textContent=e.message;}
    signature=null;await refresh();
  };
}
