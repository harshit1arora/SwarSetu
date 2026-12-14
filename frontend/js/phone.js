(() => {
  // SwarSetu is inbound only. "Call us directly" shows SwarSetu's own AI number when the server has
  // BOLNA_INBOUND_NUMBER set, otherwise "AI phone line coming soon". AU Bank's helpline is never shown here.
  const $=id=>document.getElementById(id), dialog=$('phone-sheet');
  const labels={
    en:['Talk to SwarSetu','Call us directly','AI phone line coming soon','Call SwarSetu AI','Registered callers type their MPIN on the keypad before any account details. Never say a PIN or code aloud.','Use browser instead','Close'],
    hi:['स्वरसेतु से बात करें','हमें सीधे कॉल करें','AI फ़ोन लाइन जल्द आ रही है','स्वरसेतु AI को कॉल करें','रजिस्टर्ड कॉलर खाते की जानकारी से पहले कीपैड पर एम-पिन डालते हैं। पिन या कोड कभी बोलकर न बताएँ।','ब्राउज़र इस्तेमाल करें','बंद करें'],
    mix:['SwarSetu se baat karein','Seedha call karein','AI phone line jald aa rahi hai','SwarSetu AI ko call karein','Registered callers account details se pehle keypad par MPIN daalte hain. PIN ya code kabhi bol kar mat bataiye.','Browser use karein','Band karein'],
    gu:['સ્વરસેતુ સાથે વાત કરો','અમને સીધો કૉલ કરો'],
    mr:['स्वरसेतूशी बोला','आम्हाला थेट कॉल करा'],
    ta:['ஸ்வர்சேதுவுடன் பேசுங்கள்','நேரடியாக அழைக்கவும்'],
    te:['స్వరసేతుతో మాట్లాడండి','నేరుగా కాల్ చేయండి'],
    kn:['ಸ್ವರಸೇತು ಜೊತೆ ಮಾತನಾಡಿ','ನೇರವಾಗಿ ಕರೆ ಮಾಡಿ'],
    ml:['സ്വരസേതുവുമായി സംസാരിക്കുക','നേരിട്ട് വിളിക്കുക'],
    bn:['স্বরসেতুর সঙ্গে কথা বলুন','সরাসরি কল করুন'],
    pa:['ਸਵਰਸੇਤੂ ਨਾਲ ਗੱਲ ਕਰੋ','ਸਿੱਧੀ ਕਾਲ ਕਰੋ'],
    as:['স্বৰসেতুৰ সৈতে কথা পাতক','পোনপটীয়াকৈ কল কৰক'],
    or:['ସ୍ୱରସେତୁ ସହ କଥା ହୁଅନ୍ତୁ','ସିଧାସଳଖ କଲ୍ କରନ୍ତୁ']
  };
  const lang=()=>$('site-language')?.value||'en';
  const text=i=>(labels[lang()]||labels.en)[i]||labels.en[i];
  function translate(){
    $('browser-talk').textContent=text(0);$('inbound').textContent=text(1);
    $('phone-title').textContent=text(1);$('phone-browser').textContent=text(5);$('phone-close').textContent=text(6);
  }
  translate();$('site-language')?.addEventListener('change',translate);
  async function open(){
    const direct=$('ai-inbound');
    direct.hidden=true;direct.removeAttribute('href');$('phone-rules').hidden=true;
    $('phone-notice').textContent='…';dialog.showModal();
    let number='';
    try{
      const response=await fetch('/api/voice/options',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
      const options=await response.json();
      if(response.ok&&options.inbound&&/^\+[1-9]\d{7,14}$/.test(options.aiNumber))number=options.aiNumber;
    }catch{/* Treat an unreachable server as "not live yet". */}
    if(!dialog.open)return;
    if(number){
      direct.href='tel:'+number;direct.textContent=text(3)+' · '+number;direct.hidden=false;
      $('phone-notice').textContent='';$('phone-rules').textContent=text(4);$('phone-rules').hidden=false;
    }else $('phone-notice').textContent=text(2);
  }
  $('phone-close').onclick=()=>dialog.close();
  $('inbound').onclick=open;
  if(new URLSearchParams(location.search).get('phone')==='inbound')open();
})();
