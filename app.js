const el = id => document.getElementById(id);
async function api(path, data) {
  const response = await fetch('/api/' + path, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const value = await response.json();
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
  const locale = () => el('lang').value === 'en' ? 'en-IN' : 'hi-IN';
  const phrase = (english, hindi, mixed) => ({en:english, hi:hindi, mix:mixed})[el('lang').value];
  // Some engines populate their voice catalogue only after the first request.
  speech?.getVoices();
  function playbackVoice(language) {
    const available = speech.getVoices();
    const tag = voice => voice.lang.toLowerCase().replaceAll('_','-');
    const indian = available.filter(voice => tag(voice) === language.toLowerCase());
    const knownFemale = /\b(Neerja|Heera|Veena|Aditi|Kajal|Swara|Kalpana|Lekha|Madhurima|Kavya|Ananya|female)\b/i;
    return indian.find(voice => knownFemale.test(voice.name)) || indian[0];
  }
  function line(who,text) {
    const p=document.createElement('p'), label=document.createElement('strong');
    p.className=who==='Caller'?'caller':who==='Assistant'?'assistant':'source';label.textContent=who==='Assistant'?'SwarSetu':who; p.append(label,document.createTextNode(text));el('log').append(p);el('log').scrollTop=el('log').scrollHeight;
  }
  function say(text) {
    line('Assistant',text);
    lastReply = {text, language:locale()};
    el('replay').disabled = !speech;
    play(text, locale(), 0.91);
  }
  function play(text, language, rate) {
    if (!speech) return;
    speech.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = language;
    const voice = playbackVoice(utterance.lang);
    if (voice) utterance.voice = voice;
    utterance.rate = rate;
    utterance.pitch = 1;
    utterance.volume = 0.9;
    speech.speak(utterance);
  }
  el('replay').onclick=()=>{if(lastReply)play(lastReply.text,lastReply.language,0.78);};
  el('sample').disabled=!speech;
  el('testmic').disabled=!Recognition;
  if (!Recognition || !speech) el('audio-result').textContent='Some audio features are unavailable in this browser.';
  el('sample').onclick=()=>{
    const text=phrase('Namaste. Can you hear my voice clearly?', 'नमस्ते। क्या मेरी आवाज़ साफ़ सुनाई दे रही है?', 'नमस्ते। मेरी voice clear सुनाई दे रही है?');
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
    el('start').disabled=active;el('end').disabled=!active;el('mic').disabled=!active||!Recognition;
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
        say(phrase(
          'Your card ending in '+digits+' is now blocked. Your receipt number is '+receipt+'. Would you like help getting a replacement?',
          digits+' वाला आपका कार्ड अब ब्लॉक हो गया है। आपकी रसीद का नंबर है '+receipt+'। क्या मैं नया कार्ड लेने का तरीका बताऊँ?',
          'आपका card ending '+digits+' अब block हो गया है। आपका receipt number है '+receipt+'। क्या मैं replacement के steps बताऊँ?'));
      }
      if (s.state === 'declined' || s.state === 'expired') {
        say(phrase('Your card status is unchanged. If you would like to try again, I can start a fresh request.',
          'आपके कार्ड की स्थिति पहले जैसी है। आप चाहें तो मैं नया अनुरोध शुरू कर सकती हूँ।',
          'आपका card status पहले जैसा है। आप चाहें तो मैं नई request शुरू कर सकती हूँ।'));
      }
    }
  }
  el('start').onclick=async()=>{
    try{
      el('start').disabled=true;const s=await api('start',{lang:el('lang').value});call=s.call;
      el('code').textContent=s.code;el('pin').textContent=s.pin;el('log').replaceChildren();lastState='idle';
      controls(true);
      say(phrase('Namaste. I’m SwarSetu, your demo banking assistant. How may I help you with your debit card today?',
        'नमस्ते। मैं स्वरसेतु, आपकी डेमो बैंकिंग सहायक हूँ। बताइए, आपके डेबिट कार्ड के बारे में मैं आपकी क्या मदद कर सकती हूँ?',
        'नमस्ते। मैं स्वरसेतु, आपकी demo banking assistant हूँ। बताइए, आपके debit card के लिए मैं कैसे मदद कर सकती हूँ?'));
      el('hint').textContent=Recognition?'Press Speak for each turn. Press again to finish.':'This browser has no speech recognition. Type your turn or open this URL in Chrome.';
      await refresh();timer=setInterval(()=>refresh().catch(e=>el('hint').textContent=e.message),900);
    } catch(e){el('hint').textContent=e.message;if(!call)controls(false);}
  };
  async function turn(text) {
    if(!text.trim()||!call||busy)return;busy=true;const id=call;speech?.cancel();line('Caller',text);
    try{const r=await api('turn',{call:id,text,lang:el('lang').value});if(id!==call)return;say(r.text);if(r.source)line('Knowledge source',r.source);await refresh();}
    catch(e){el('hint').textContent=e.message;}finally{busy=false;}
  }
  el('turn').onsubmit=e=>{e.preventDefault();if(busy)return;turn(el('words').value);el('words').value='';};
  el('mic').onclick=()=>listen(false);
  el('testmic').onclick=()=>listen(true);
  function listen(test) {
    if(recognition){recognition.stop();return;}
    speech?.cancel();const r=new Recognition();recognition=r;r.lang=locale();r.interimResults=false;
    const result=el(test?'audio-result':'hint');
    const button=el(test?'testmic':'mic');
    r.onresult=e=>{const text=e.results[0][0].transcript;if(test)result.textContent='Heard: '+text;else turn(text);};
    r.onerror=e=>result.textContent='Microphone: '+e.error+'. You can type this turn.';
    r.onend=()=>{recognition=null;button.textContent=test?'Test microphone':'Speak';};
    try{r.start();button.textContent='Finish speaking';if(test)result.textContent='Listening…';}catch(e){r.onend();result.textContent=e.message;}
  };
  el('end').onclick=async()=>{
    try{recognition?.abort();await api('end',{call});clearInterval(timer);call=null;speech?.cancel();controls(false);el('state').textContent='Call ended';el('code').textContent=el('pin').textContent='—';}
    catch(e){el('hint').textContent=e.message;}
  };
  window.addEventListener('pagehide',()=>{if(call)fetch('/api/end',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({call}),keepalive:true}).catch(()=>{});});
}
function bankApp(){
  let session,op,selected,signature;
  async function refresh(){
    const w=await api('wallet',{session});
    countdown(w.until);
    const next=JSON.stringify(w);if(next===signature)return;signature=next;op=w.op;selected=null;
    el('cards').replaceChildren();const pending=Boolean(w.live&&w.state==='pending');
    el('approve').disabled=true;el('decline').disabled=!pending;
    el('review').textContent=w.receipt?'Block receipt '+w.receipt:pending?'Select the lost card to review your approval.':'Request status: '+w.state;
    for(const card of w.cards){
      const label=document.createElement('label'),radio=document.createElement('input');radio.type='radio';radio.name='card';radio.disabled=!pending||!!card.blocked;
      label.append(radio,document.createTextNode(' Debit •••• '+card.last4+' · '+(card.blocked?'Blocked':'Active')));el('cards').append(label);
      radio.onchange=()=>{selected=card.last4;el('approve').disabled=false;el('review').textContent='Approve blocking debit card ending '+selected+'?';};
    }
  }
  el('login').onsubmit=async e=>{e.preventDefault();try{
    const r=await api('login',{code:el('pair').value.trim().toUpperCase(),pin:el('pass').value.trim()});session=r.session;
    el('pass').value='';el('login').hidden=true;el('wallet').hidden=false;el('notice').textContent='Signed in to your demo wallet.';await refresh();
    setInterval(()=>refresh().catch(e=>el('notice').textContent=e.message),1000);
  }catch(e){el('notice').textContent=e.message;}};
  for(const action of ['approve','decline'])el(action).onclick=async()=>{
    el('approve').disabled=el('decline').disabled=true;
    try{await api(action,{session,op,card:selected});el('notice').textContent=action==='approve'?'Block confirmed.':'Request declined.';}
    catch(e){el('notice').textContent=e.message;}
    signature=null;await refresh();
  };
}
