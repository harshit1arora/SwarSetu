(() => {
  // SwarSetu is inbound only. "Call us directly" shows SwarSetu's own AI number when the server has
  // a verified provider number set, otherwise "AI phone line coming soon". AU Bank's helpline is never shown here.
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
  const mobile={
    en:['Scan to call','Scan, sign in and allow microphone access.','US number · International rates may apply. General questions only. Never share a PIN or OTP.'],
    hi:['स्कैन करके कॉल करें','स्कैन करें, साइन इन करें और माइक्रोफ़ोन की अनुमति दें।','अमेरिकी नंबर · अंतरराष्ट्रीय शुल्क लग सकता है। केवल सामान्य सवाल पूछें। पिन या ओटीपी न बताएं।'],
    mix:['Scan karke call karein','Scan karein, sign in karein aur mic ki permission dein.','US number · International charges lag sakte hain. Sirf general sawaal. PIN ya OTP na batayein.'],
    gu:['સ્કૅન કરીને કૉલ કરો','સ્કૅન કરો, સાઇન ઇન કરો અને માઇકની મંજૂરી આપો.','અમેરિકન નંબર · આંતરરાષ્ટ્રીય શુલ્ક લાગી શકે છે. ફક્ત સામાન્ય પ્રશ્નો. પિન કે OTP ન આપો.'],
    mr:['स्कॅन करून कॉल करा','स्कॅन करा, साइन इन करा आणि माइकला परवानगी द्या.','अमेरिकेचा नंबर · आंतरराष्ट्रीय शुल्क लागू शकते. फक्त सामान्य प्रश्न. पिन किंवा OTP सांगू नका.'],
    ta:['ஸ்கேன் செய்து அழைக்கவும்','ஸ்கேன் செய்து உள்நுழைந்து மைக்கை அனுமதிக்கவும்.','அமெரிக்க எண் · சர்வதேச கட்டணம் பொருந்தலாம். பொதுக் கேள்விகள் மட்டும். PIN, OTP பகிர வேண்டாம்.'],
    te:['స్కాన్ చేసి కాల్ చేయండి','స్కాన్ చేసి సైన్ ఇన్ చేసి మైక్ అనుమతి ఇవ్వండి.','అమెరికా నంబర్ · అంతర్జాతీయ ఛార్జీలు వర్తించవచ్చు. సాధారణ ప్రశ్నలు మాత్రమే. PIN, OTP చెప్పకండి.'],
    kn:['ಸ್ಕ್ಯಾನ್ ಮಾಡಿ ಕರೆ ಮಾಡಿ','ಸ್ಕ್ಯಾನ್ ಮಾಡಿ, ಲಾಗಿನ್ ಮಾಡಿ ಮತ್ತು ಮೈಕ್ ಅನುಮತಿ ನೀಡಿ.','ಅಮೆರಿಕದ ಸಂಖ್ಯೆ · ಅಂತರರಾಷ್ಟ್ರೀಯ ಶುಲ್ಕ ಅನ್ವಯಿಸಬಹುದು. ಸಾಮಾನ್ಯ ಪ್ರಶ್ನೆಗಳು ಮಾತ್ರ. PIN, OTP ಹೇಳಬೇಡಿ.'],
    ml:['സ്കാൻ ചെയ്ത് വിളിക്കുക','സ്കാൻ ചെയ്ത് ലോഗിൻ ചെയ്യുക. മൈക്ക് അനുവദിക്കുക.','യുഎസ് നമ്പർ · അന്താരാഷ്ട്ര നിരക്ക് ബാധകമായേക്കാം. പൊതുവായ ചോദ്യങ്ങൾ മാത്രം. PIN, OTP പറയരുത്.'],
    bn:['স্ক্যান করে কল করুন','স্ক্যান করে সাইন ইন করুন এবং মাইকের অনুমতি দিন।','মার্কিন নম্বর · আন্তর্জাতিক চার্জ লাগতে পারে। শুধু সাধারণ প্রশ্ন। পিন বা OTP বলবেন না।'],
    pa:['ਸਕੈਨ ਕਰਕੇ ਕਾਲ ਕਰੋ','ਸਕੈਨ ਕਰੋ, ਸਾਈਨ ਇਨ ਕਰੋ ਅਤੇ ਮਾਈਕ ਦੀ ਇਜਾਜ਼ਤ ਦਿਓ।','ਅਮਰੀਕੀ ਨੰਬਰ · ਅੰਤਰਰਾਸ਼ਟਰੀ ਖਰਚਾ ਲੱਗ ਸਕਦਾ ਹੈ। ਸਿਰਫ਼ ਆਮ ਸਵਾਲ। ਪਿੰਨ ਜਾਂ OTP ਨਾ ਦੱਸੋ।'],
    as:['স্কেন কৰি কল কৰক','স্কেন কৰি ছাইন ইন কৰক আৰু মাইকৰ অনুমতি দিয়ক।','আমেৰিকাৰ নম্বৰ · আন্তঃৰাষ্ট্ৰীয় মাচুল লাগিব পাৰে। কেৱল সাধাৰণ প্ৰশ্ন। পিন বা OTP নক’ব।'],
    or:['ସ୍କାନ୍ କରି କଲ୍ କରନ୍ତୁ','ସ୍କାନ୍ କରି ସାଇନ୍ ଇନ୍ କରନ୍ତୁ ଓ ମାଇକ୍ ଅନୁମତି ଦିଅନ୍ତୁ।','ଆମେରିକା ନମ୍ବର · ଅନ୍ତର୍ଜାତୀୟ ଶୁଳ୍କ ଲାଗିପାରେ। କେବଳ ସାଧାରଣ ପ୍ରଶ୍ନ। PIN ବା OTP କୁହନ୍ତୁ ନାହିଁ।']
  };
  $('scan-call').onclick=()=>$('qr-call').showModal();
  function translate(){
    const copy=mobile[lang()]||mobile.en;
    $('scan-call').textContent=$('qr-title').textContent=copy[0];
    $('qr-help').textContent=copy[1];
    $('qr-open').textContent=text(0);
    $('qr-call').querySelector('button').setAttribute('aria-label',text(6));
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
      $('phone-notice').textContent='';$('phone-rules').textContent=number.startsWith('+1')?(mobile[lang()]||mobile.en)[2]:text(4);$('phone-rules').hidden=false;
    }else $('phone-notice').textContent=text(2);
  }
  $('phone-close').onclick=()=>dialog.close();
  $('inbound').onclick=open;
  if(new URLSearchParams(location.search).get('phone')==='inbound')open();
})();
