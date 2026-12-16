// Direct and QR links share the authenticated browser desk.
(() => {
  const $=id=>document.getElementById(id);
  const titles={
    en:["Talk to SwarSetu", "Close", "Scan to call", "Scan, sign in and allow microphone access."],
    hi:["स्वरसेतु से बात करें", "बंद करें", "स्कैन करके कॉल करें", "स्कैन करें, साइन इन करें और माइक्रोफ़ोन की अनुमति दें।"],
    mix:["SwarSetu se baat karein", "Band karein", "Scan karke call karein", "Scan karein, sign in karein aur mic ki permission dein."],
    gu:["સ્વરસેતુ સાથે વાત કરો", "Close", "સ્કૅન કરીને કૉલ કરો", "સ્કૅન કરો, સાઇન ઇન કરો અને માઇકની મંજૂરી આપો."],
    mr:["स्वरसेतूशी बोला", "Close", "स्कॅन करून कॉल करा", "स्कॅन करा, साइन इन करा आणि माइकला परवानगी द्या."],
    ta:["ஸ்வர்சேதுவுடன் பேசுங்கள்", "Close", "ஸ்கேன் செய்து அழைக்கவும்", "ஸ்கேன் செய்து உள்நுழைந்து மைக்கை அனுமதிக்கவும்."],
    te:["స్వరసేతుతో మాట్లాడండి", "Close", "స్కాన్ చేసి కాల్ చేయండి", "స్కాన్ చేసి సైన్ ఇన్ చేసి మైక్ అనుమతి ఇవ్వండి."],
    kn:["ಸ್ವರಸೇತು ಜೊತೆ ಮಾತನಾಡಿ", "Close", "ಸ್ಕ್ಯಾನ್ ಮಾಡಿ ಕರೆ ಮಾಡಿ", "ಸ್ಕ್ಯಾನ್ ಮಾಡಿ, ಲಾಗಿನ್ ಮಾಡಿ ಮತ್ತು ಮೈಕ್ ಅನುಮತಿ ನೀಡಿ."],
    ml:["സ്വരസേതുവുമായി സംസാരിക്കുക", "Close", "സ്കാൻ ചെയ്ത് വിളിക്കുക", "സ്കാൻ ചെയ്ത് ലോഗിൻ ചെയ്യുക. മൈക്ക് അനുവദിക്കുക."],
    bn:["স্বরসেতুর সঙ্গে কথা বলুন", "Close", "স্ক্যান করে কল করুন", "স্ক্যান করে সাইন ইন করুন এবং মাইকের অনুমতি দিন।"],
    pa:["ਸਵਰਸੇਤੂ ਨਾਲ ਗੱਲ ਕਰੋ", "Close", "ਸਕੈਨ ਕਰਕੇ ਕਾਲ ਕਰੋ", "ਸਕੈਨ ਕਰੋ, ਸਾਈਨ ਇਨ ਕਰੋ ਅਤੇ ਮਾਈਕ ਦੀ ਇਜਾਜ਼ਤ ਦਿਓ।"],
    as:["স্বৰসেতুৰ সৈতে কথা পাতক", "Close", "স্কেন কৰি কল কৰক", "স্কেন কৰি ছাইন ইন কৰক আৰু মাইকৰ অনুমতি দিয়ক।"],
    or:["ସ୍ୱରସେତୁ ସହ କଥା ହୁଅନ୍ତୁ", "Close", "ସ୍କାନ୍ କରି କଲ୍ କରନ୍ତୁ", "ସ୍କାନ୍ କରି ସାଇନ୍ ଇନ୍ କରନ୍ତୁ ଓ ମାଇକ୍ ଅନୁମତି ଦିଅନ୍ତୁ।"]
  };
  function translate(){
    const [talk,close,scan,help]=titles[$('site-language')?.value]||titles.en;
    $('browser-talk').textContent=$('qr-open').textContent=talk;
    $('scan-call').textContent=$('qr-title').textContent=scan;
    $('qr-help').textContent=help;
    $('qr-call').querySelector('button').setAttribute('aria-label',SiteUI.get($('site-language').value).close);
  }
  translate();
  $('site-language')?.addEventListener('change',translate);
  const open=()=>$('qr-call').showModal();
  $('scan-call').onclick=open;
  if(new URLSearchParams(location.search).get('phone')==='inbound')open();
})();
