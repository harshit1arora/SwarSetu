(() => {
  const $=id=>document.getElementById(id), dialog=$('phone-sheet'), form=$('phone-form');
  const labels={
    en:['Talk to SwarSetu','Request a call','Call us directly'],
    hi:['स्वरसेतु से बात करें','कॉल का अनुरोध करें','हमें सीधे कॉल करें'],
    mix:['SwarSetu se baat karein','Call mangayein','Seedha call karein'],
    gu:['સ્વરસેતુ સાથે વાત કરો','કૉલની વિનંતી કરો','અમને સીધો કૉલ કરો'],
    mr:['स्वरसेतूशी बोला','कॉलची विनंती करा','आम्हाला थेट कॉल करा'],
    ta:['ஸ்வர்சேதுவுடன் பேசுங்கள்','அழைப்பைக் கோருங்கள்','நேரடியாக அழைக்கவும்'],
    te:['స్వరసేతుతో మాట్లాడండి','కాల్ కోరండి','నేరుగా కాల్ చేయండి'],
    kn:['ಸ್ವರಸೇತು ಜೊತೆ ಮಾತನಾಡಿ','ಕರೆ ಕೋರಿರಿ','ನೇರವಾಗಿ ಕರೆ ಮಾಡಿ'],
    ml:['സ്വരസേതുവുമായി സംസാരിക്കുക','കോൾ അഭ്യർത്ഥിക്കുക','നേരിട്ട് വിളിക്കുക'],
    bn:['স্বরসেতুর সঙ্গে কথা বলুন','কলের অনুরোধ করুন','সরাসরি কল করুন'],
    pa:['ਸਵਰਸੇਤੂ ਨਾਲ ਗੱਲ ਕਰੋ','ਕਾਲ ਦੀ ਬੇਨਤੀ ਕਰੋ','ਸਿੱਧੀ ਕਾਲ ਕਰੋ'],
    as:['স্বৰসেতুৰ সৈতে কথা পাতক','কলৰ অনুৰোধ কৰক','পোনপটীয়াকৈ কল কৰক'],
    or:['ସ୍ୱରସେତୁ ସହ କଥା ହୁଅନ୍ତୁ','କଲ୍ ପାଇଁ ଅନୁରୋଧ କରନ୍ତୁ','ସିଧାସଳଖ କଲ୍ କରନ୍ତୁ']
  };
  const lang=()=>$('site-language')?.value||'en';
  function translate(){
    ['browser-talk','callback','inbound'].forEach((id,i)=>$(id).textContent=(labels[lang()]||labels.en)[i]);
  }
  translate();$('site-language')?.addEventListener('change',translate);
  for(const [id,p] of Object.entries(SWAR_LANGUAGES)){
    const option=new Option(id==='as'?p.name+' · browser only':p.name,id);
    option.disabled=id==='as';$('phone-lang').add(option);
  }
  let mode,call,timer,pending=false,callLanguage;
  const notice=t=>$('phone-notice').textContent=t;
  async function api(action,data={}){
    const response=await fetch('/api/voice/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
    const result=await response.json();
    if(response.status===401){
      $('phone-login').href='/account?phone='+mode;$('phone-login').hidden=false;form.hidden=true;
    }
    if(!response.ok)throw Error(result.error||'Service unavailable.');
    return result;
  }
  async function open(which){
    const direct=$('ai-inbound');
    direct.hidden=true;direct.removeAttribute('href');
    $('bank-support').hidden=which!=='inbound';
    mode=which;$('phone-submit').disabled=false;form.reset();$('phone-lang').value=lang();
    $('phone-title').textContent=$(mode).textContent;
    $('phone-submit').textContent=mode==='callback'?'Call me now':'Get my call link';
    form.hidden=$('phone-live').hidden=$('phone-login').hidden=true;
    $('phone-browser').hidden=false;$('phone-close').textContent='Close';
    notice('Checking phone availability…');dialog.showModal();
    try{
      const options=await api('options');
      if(!dialog.open||mode!==which)return;
      if(mode==='inbound' && options.inbound && /^\+[1-9]\d{7,14}$/.test(options.aiNumber)){
        direct.href='tel:'+options.aiNumber;
        direct.textContent='Call SwarSetu AI · '+options.aiNumber;
        direct.hidden=false;
      }
      if(mode==='inbound'&&!options.inbound){
        notice('The SwarSetu AI line is currently unavailable. Request a callback or use the browser.');
        return;
      }
      if(mode==='callback'&&options.callback){
        const existing=await api('resume');
        if(!dialog.open||mode!==which)return;
        if(existing.call){await attach(existing);return;}
      }
      if(lang()==='as'){notice('Assamese voice is available on the browser call desk.');return;}
      form.hidden=!options[mode];
      notice(form.hidden?'This phone line is not connected yet. Browser calls are available.':
        mode==='callback'?'Enter your verified number. Call me now automatically requests one incoming call. Keep this page open.':
        'Dial the AI line for general help. For personal details, get a call link below before dialing and confirm it here. Never share an OTP or MPIN.');
    }catch(e){notice(e.message);}
  }
  async function refresh(action='status'){
    const id=call;if(!id)return;
    try{
      const s=await api(action,{call:id});if(id!==call)return;
      $('link-confirm').hidden=s.phase!=='review';
      $('pair-code').hidden=mode==='callback'||s.phase!=='waiting';
      $('review-phone').hidden=s.state!=='pending';
      $('phone-feed').replaceChildren(...(s.decisions||[]).slice(0,4).map(d=>{
        const item=document.createElement('li');item.textContent=[d.outcome,d.source].filter(Boolean).join(' · ');return item;
      }));
      if(s.phase==='ended'){
        call=null;
        $('phone-live').hidden=true;
        $('phone-browser').hidden=false;
        $('phone-close').textContent='Close';
        if(mode==='callback' && s.reason && !s.linked){
          form.hidden=false;
          $('phone-lang').value=callLanguage;
        }
        notice(s.linked ? (callLanguage==='hi'?'कॉल समाप्त हो गई।':'Phone call ended.') :
          s.reason==='busy'?(callLanguage==='hi'
          ?'कॉल नहीं जुड़ी। नेटवर्क ने लाइन व्यस्त बताई। फ़ोन नहीं बजा तो स्पैम और ब्लॉक की गई कॉल की सूची देखें।'
          :'The carrier reported busy. If your phone never rang, check spam and blocked calls or use the browser desk.'):
          s.reason?(callLanguage==='hi'?'कॉल नहीं जुड़ी। फिर कोशिश करें या ब्राउज़र इस्तेमाल करें।':'Call ended before linking ('+s.reason+'). Try again or use the browser.'):'Link expired. Close and start again.');
        return;
      }
      const waiting=mode==='callback'
        ? (callLanguage==='hi'?'कॉल का अनुरोध स्वीकार हो गया है। फ़ोन आने पर उठाएँ। सीधे अपना सवाल पूछें।':
          'Callback accepted. Answer your phone when it rings. Ask your question directly. No spoken code is needed.')
        : 'When prompted, read only this 8-digit call link. It expires in 3 minutes.';
      if(s.phase==='waiting'&&s.provider==='ringing'){
        notice(callLanguage==='hi'?'नेटवर्क कॉल मिला रहा है।':'The carrier reports ringing.');
      }else notice(({waiting,dialing:'Waiting for the phone provider. Please do not submit another request.',
        uncertain:callLanguage==='hi'?'कॉल की पुष्टि नहीं हुई। कृपया रुकें, दोबारा कॉल न करें।':'Delivery is unconfirmed. Wait for this attempt to finish before requesting another call.',
        review:'Confirm only if you just read the link on your own call.',
        active:'Linked. Ask your question by phone. End the call on your phone when finished.'})[s.phase]);
    }catch(e){notice(e.message);}
    if(call===id)timer=setTimeout(()=>refresh(),2200);
  }
  $('link-confirm').onclick=()=>{clearTimeout(timer);refresh('confirm');};
  async function attach(result){
      call=result.call;callLanguage=result.lang||callLanguage;form.hidden=$('phone-browser').hidden=true;
      $('phone-live').hidden=false;$('phone-close').textContent='Disconnect link';
      $('review-phone').href='/bank#'+encodeURIComponent(call);
      $('review-phone').hidden=$('link-confirm').hidden=true;
      $('dial-number').hidden=!result.number;
      $('dial-number').href='tel:'+result.number;$('dial-number').textContent=result.number;
      $('pair-code').textContent=result.linkCode||'';$('pair-code').hidden=!result.linkCode;
      $('phone-feed').replaceChildren();await refresh();
  }
  form.onsubmit=async e=>{
    e.preventDefault();if(pending)return;
    pending=true;$('phone-submit').disabled=true;notice('Preparing your call…');
    try{
      callLanguage=$('phone-lang').value;
      const result=await api('start',{mode,lang:callLanguage,phone:form.elements.phone.value.trim()});
      await attach(result);
    }catch(e){notice(e.message);}finally{pending=false;$('phone-submit').disabled=false;}
  };
  async function close(){
    if(pending)return;
    clearTimeout(timer);
    if(call){
      try{await api('end',{call});}catch(e){notice(e.message);return;}
      call=null;
    }
    form.reset();$('pair-code').textContent='';dialog.close();
  }
  $('phone-close').onclick=close;
  dialog.oncancel=e=>{e.preventDefault();close();};
  window.addEventListener('pagehide',()=>{if(call&&mode==='inbound')fetch('/api/voice/end',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({call}),keepalive:true});});
  for(const which of ['callback','inbound'])$(which).onclick=()=>open(which);
  const requested=new URLSearchParams(location.search).get('phone');
  if(['callback','inbound'].includes(requested))open(requested);
})();
