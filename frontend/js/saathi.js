// Landing-page guide. Text stays local. Short microphone recordings go to the speech service.
(() => {
  const host = document.createElement('div');
  host.setAttribute('role','complementary');

  host.id = 'saathi';
  host.setAttribute('aria-label','Saathi page guide');
  const root = host.attachShadow({mode:'open'});
  const paths = {
    mic:'M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0ZM5 11v1a7 7 0 0 0 14 0v-1M12 19v3',
    card:'M4 5h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2ZM2 10h20M6 15h3',
    calc:'M6 2h12q2 0 2 2v16q0 2-2 2H6q-2 0-2-2V4q0-2 2-2ZM8 7h8M8 12h.1m4 0h.1m4 0h.1M8 17h.1m4 0h.1m4 0h.1',
    reset:'M3 4v6h6M3 10a9 9 0 1 1 1.2 7',
    down:'m6 9 6 6 6-6', close:'M6 6l12 12M18 6 6 18',
    arrow:'M6 18 18 6M7 6h11v11', send:'M12 20V4m-7 7 7-7 7 7',
    wave:'M3 10v4M7.5 6v12M12 3v18M16.5 8v8M21 10v4'
  };
  const icon = name => `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${paths[name]}"/></svg>`;
  const mark = `<svg viewBox="0 0 40 40" aria-hidden="true" class="mark">
    <path d="M9 32C-2 23 3 5 20 5c10 0 17 6 17 15S30 35 20 35l-4-.4-8 2Z" fill="white" stroke="none"/>
    <g stroke="#e65b12" stroke-width="3.1"><path d="M10 19v3"/><path d="M15 15v10"/><path d="M20 12v16"/><path d="M25 16v8"/><path d="M30 18v3"/></g></svg>`;
  const actions = [
    ['wave','Start voice banking','/desk'],
    ['card','Manage my card','/desk'],
    ['calc','Calculate EMI','/explore#calculator'],
    ['arrow','Sign in','/account'],
    ['arrow','Sign up','/account?mode=signup'],
    ['arrow','History','/history'],['arrow','Profile','/profile'],
    ['arrow','Products','/explore#products'],['arrow','FAQ','/explore#faq'],
    ['arrow','Help','/explore#resources'],['arrow','Approval','/bank']
  ];
  const link = ([glyph,label,url]) => `<a class="option" href="${url}"><i>${icon(glyph)}</i>${label}${icon('arrow')}</a>`;
  const css = new URL('/saathi.css',location.href);
  css.search = new URL(document.currentScript.src).search;
  root.innerHTML = `<style>:host{display:none}</style><link rel="stylesheet" href="${css}">
    <section role="dialog" aria-label="Saathi" hidden id="panel">
      <header><i class="brand">${mark}</i><div><b>Saathi</b><small>SwarSetu assistant</small></div>
        <button title="Reset chat" id="reset">${icon('reset')}</button>
        <button title="Minimize" id="min">${icon('down')}</button>
        <button title="Close" id="close">${icon('close')}</button>
      </header>
      <main>
        <h2>Namaste!<br>How can I <em>help?</em></h2>
        <p>Choose a shortcut or type where you’d like to go.</p>
        <div class="helpers"><button id="senior"></button><button id="again"></button><button id="back"></button><button id="resume"></button></div>
        <nav>${actions.slice(0,3).map(link).join('')}</nav>
        <div role="log" aria-live="polite"></div>
      </main>
      <footer><small id="status" role="status"></small><form><input maxlength="180" autocomplete="off" aria-label="Message Saathi" placeholder="Ask Saathi…">
        <button type="button" id="mic" aria-pressed="false">${icon('mic')}</button>
        <button id="send" aria-label="Send" disabled>${icon('send')}</button></form>
        <small>Never share an OTP, PIN or password.</small>
      </footer>
    </section>
    <button id="launch" aria-label="Ask Saathi" aria-controls="panel" aria-expanded="false">${mark}<span>Ask Saathi</span></button>`;

  const $ = selector=>root.querySelector(selector);
  const panel=$('#panel'), launch=$('#launch'), input=$('input'), log=$('[role=log]');

  let instruction;
  function helpers(){
    const code=current(),a=Assistance.labels(code);
    $('#senior').textContent='Aa · '+a[0];
    $('#senior').setAttribute('aria-pressed',String(Assistance.senior()));
    $('#again').textContent='↻ '+packs[code].replay;
    $('#back').textContent='← '+a[1];
    $('#back').hidden=!prior();
    $('#resume').textContent='↗ '+a[2];
    $('#resume').hidden=!Assistance.resumable();
  }
  function prior(){
    const path=sessionStorage.getItem('saathi-previous');
    return ['/desk','/explore','/account','/history','/profile','/bank'].includes(path)?path:null;
  }
  function note(text,alert=false){
    const line=document.createElement('div');
    line.className='reply';
    if(alert)line.setAttribute('role','alert');
    line.textContent=text;
    log.append(line);
    instruction=text;
    $('main').scrollTop=$('main').scrollHeight;
  }
  function repeat(){
    stopMic();
    const code=current(),p=packs[code];
    const text=instruction||copy[code][1];
    if(!pendingChoice)note(text);
    if(window.speechSynthesis){
      speechSynthesis.cancel();
      const u=new SpeechSynthesisUtterance(text);
      u.lang=p.locale;u.rate=Assistance.senior()?.78:1;
      speechSynthesis.speak(u);
    }
  }
  $('#again').onclick=repeat;
  $('#senior').onclick=()=>{Assistance.toggle();helpers();};
  $('#back').onclick=()=>{if(prior()){JourneyStats.navigate(prior());location.assign(prior());}};
  $('#resume').onclick=()=>{if(Assistance.resumable()){handoff(null);JourneyStats.navigate('/desk');location.assign('/desk');}};
  function reset(){
    instruction=null;
    clearChoices();
    stopMic();
    log.replaceChildren();
    input.value='';
    $('#send').disabled=true;
    $('main').scrollTop=0;
  }
  function toggle(open){
    if(open)helpers();else {stopMic();window.speechSynthesis?.cancel();}
    panel.hidden=!open;
    launch.hidden=open;
    launch.setAttribute('aria-expanded',String(open));
    (open?$('#min'):launch).focus({preventScroll:true});
  }
  launch.onclick=()=>toggle(true);
  $('#min').onclick=()=>toggle(false);
  $('#reset').onclick=()=>{reset();input.focus();};
  $('#close').onclick=()=>{reset();toggle(false);};
  document.addEventListener('keydown',e=>{
    if(!panel.hidden && e.key==='Escape') toggle(false);
  });
  const picker=document.querySelector('#site-language');
  const packs=window.SWAR_LANGUAGES;
  const current=()=>packs[picker.value]?picker.value:'en';
  const copy={
    en:['How can I help?','Choose a shortcut, type or speak.','Never share an OTP, PIN or password.'],
    hi:['मैं कैसे मदद करूँ?','विकल्प चुनें, लिखें या बोलें।','ओटीपी, पिन या पासवर्ड न बताएं।'],
    mix:['Kaise madad karun?','Option chunein, type karein ya bolein.','OTP, PIN ya password share na karein.'],
    mr:['मी कशी मदत करू?','पर्याय निवडा, लिहा किंवा बोला.','ओटीपी, पिन किंवा पासवर्ड सांगू नका.'],
    gu:['હું કેવી રીતે મદદ કરું?','વિકલ્પ પસંદ કરો, લખો અથવા બોલો.','ઓટીપી, પિન કે પાસવર્ડ ન જણાવો.'],
    pa:['ਮੈਂ ਕਿਵੇਂ ਮਦਦ ਕਰਾਂ?','ਵਿਕਲਪ ਚੁਣੋ, ਲਿਖੋ ਜਾਂ ਬੋਲੋ।','ਓਟੀਪੀ, ਪਿੰਨ ਜਾਂ ਪਾਸਵਰਡ ਨਾ ਦੱਸੋ।'],
    bn:['কীভাবে সাহায্য করব?','বেছে নিন, লিখুন বা বলুন।','ওটিপি, পিন বা পাসওয়ার্ড বলবেন না।'],
    as:['কেনেকৈ সহায় কৰোঁ?','বাছনি কৰক, লিখক বা কওক।','অ’টিপি, পিন বা পাছৱৰ্ড নক’ব।'],
    or:['କିପରି ସାହାଯ୍ୟ କରିବି?','ବାଛନ୍ତୁ, ଲେଖନ୍ତୁ କିମ୍ବା କୁହନ୍ତୁ।','ଓଟିପି, ପିନ୍ କିମ୍ବା ପାସୱାର୍ଡ କୁହନ୍ତୁ ନାହିଁ।'],
    ta:['எப்படி உதவலாம்?','தேர்வு செய்யுங்கள், எழுதுங்கள் அல்லது பேசுங்கள்.','ஓடிபி, பின் அல்லது கடவுச்சொல்லைப் பகிர வேண்டாம்.'],
    te:['ఎలా సహాయం చేయగలను?','ఎంచుకోండి, రాయండి లేదా మాట్లాడండి.','ఓటీపీ, పిన్ లేదా పాస్‌వర్డ్ చెప్పకండి.'],
    kn:['ಹೇಗೆ ಸಹಾಯ ಮಾಡಲಿ?','ಆಯ್ಕೆ ಮಾಡಿ, ಬರೆಯಿರಿ ಅಥವಾ ಮಾತನಾಡಿ.','ಒಟಿಪಿ, ಪಿನ್ ಅಥವಾ ಪಾಸ್‌ವರ್ಡ್ ಹಂಚಬೇಡಿ.'],
    ml:['എങ്ങനെ സഹായിക്കാം?','തിരഞ്ഞെടുക്കുക, എഴുതുക അല്ലെങ്കിൽ സംസാരിക്കുക.','ഒടിപി, പിൻ, പാസ്‌വേഡ് എന്നിവ പറയരുത്.']
  };
  const scripts={gu:/[઀-૿]/,pa:/[਀-੿]/,or:/[଀-୿]/,ta:/[஀-௿]/,te:/[ఀ-౿]/,kn:/[ಀ-೿]/,ml:/[ഀ-ൿ]/};
  const names={hi:/\bhindi\b|हिंदी|हिन्दी/,mix:/hinglish|हिंग्लिश/,en:/\benglish\b|अंग्रेजी|इंग्लिश/,mr:/marathi|मराठी/,as:/assamese|অসমীয়া|অসমীয়া/,bn:/bengali|bangla|বাংলা/,gu:/gujarati|ગુજરાતી/,pa:/punjabi|ਪੰਜਾਬੀ/,or:/odia|oriya|ଓଡ଼ିଆ/,ta:/tamil|தமிழ்/,te:/telugu|తెలుగు/,kn:/kannada|ಕನ್ನಡ/,ml:/malayalam|മലയാളം/};
  function detect(q,hint){
    if(/(?:হিংলিছ|हिंगलिश|हिंग्लिश|hinglish)/.test(q))return 'mix';
    const named=Object.keys(names).find(k=>names[k].test(q));
    // The recognizer sometimes renders “Hinglish” as “English” mid-sentence.
    if(named==='en'&&hint==='hi'&&/[ऀ-ॿ]/.test(q)&&q.split(/\s+/).length>9&&!/english (please|में|mein)|in english/.test(q))return 'mix';
    if(named)return named;
    for(const [code,re] of Object.entries(scripts))if(re.test(q))return code;
    if(/\b(moi|mok|mur|kenekoi|kiman|kotha patibo|khulok|korok|bisaru|axomiya|asomiya)\b/.test(q))return 'as';
    if(/[ঀ-৿]/.test(q)){
      if(/[ৰৱ]|মই|মোক|আপোনা|কেনেকৈ|কেতিয়া|নেকি|লাগিব|বাছি লৈ|কৰক|খোলক|পাতিব|চাওঁ|কওক|কিমান|আছে নে/.test(q))return 'as';
      if(/আমি|আমার|বলতে|খুলুন|করুন|চাই|দেখান/.test(q))return 'bn';
      return hint==='as'||(!hint&&current()==='as')?'as':'bn';
    }
    if(/[ऀ-ॿ]/.test(q)){
      if(/मला|माझ|आहे|पाहिजे|उघड|बोला|बोलाय|कराय|किती|दाखव|चालू करा|खात्य|तुम्ही|[ळऱ]|नमस्कार|सुरू करा/.test(q))return 'mr';
      if(hint==='mr')return 'mr';
      if(/\b(voice|banking|call|desk|start|open|please|help|balance|card|block|check|show|history|payment|account|due|next)\b/.test(q))return 'mix';
      if(/मुझे|है|खोल|कीजिए|करो|बात|बताओ|मेरा|चाहिए|नमस्ते/.test(q))return 'hi';
      return hint==='mr'||(!hint&&current()==='mr')?'mr':'hi';
    }
    if(/\b(mujhe|mera|meri|mere|kab|kitna|kitni|agli|kaise|karo|karna|karni|khol\w*|chahiye|dikhao|batao|hai|hain|kya|chalu|bolo|baat|kardo|kijiye|bataiye|shuru|kar do)\b/.test(q))return 'mix';
    if(/\b(mala|majha|majhi|aahe|ahe|pahije|ughada)\b/.test(q))return 'mr';
    if(/\b(open|my|please|take|want|show|hello|start|talk|how|where|help|banking)\b/.test(q))return 'en';
    return packs[hint]?hint:current();
  }
  const desk=/બેલેન્સ|இருப்பு|ಬ್ಯಾಲೆನ್ಸ್|ബാലൻസ്|ব্যালেন্স|ਬੈਲੇਂਸ|ବାଲାନ୍ସ|బ్యాలెన్స్|బాలెన్స్|ఖాతా|బ్యాంకు|বেলেন্স|একাউণ্ট|voice|desk|bank|call|speak|talk|assistant|balance|loan|account|transaction|emi due|next emi|baat|kotha patibo|বেলেঞ্চ|টকা|মাচুল|বাকী|बात|बोल|बैंक|बँक|वॉइस|व्हॉइस|वॉयस|डेस्क|कॉल|सहायक|खात|बैलेंस|शिल्लक|आवाज|વાત|બોલ|બેંક|વૉઇસ|કૉલ|குரல்|பேச|வங்கி|அழை|మాట్లా|వాయిస్|బ్యాంక|కాల్|ಮಾತ|ಧ್ವನಿ|ಬ್ಯಾಂ|ಕರೆ|സംസാര|ശബ്ദ|ബാങ്ക|വിളി|কথা|ভয়েস|ব্যাং|বেংক|মাত|কণ্ঠ|কল |ਗੱਲ|ਬੋਲ|ਬੈਂਕ|ਆਵਾਜ਼|ਕਾਲ|କଥା|ବ୍ୟାଙ୍କ|ସ୍ୱର|କଲ୍/;
  const card=/card|कार्ड|કાર્ડ|கார்டு|அட்டை|కార్డ|ಕಾರ್ಡ್|കാർഡ്|কার্ড|কাৰ্ড|ਕਾਰਡ|କାର୍ଡ/;
  const calc=/calculat|कैलकु|कॅल्क्यु|ગણતરી|கணக்கி|లెక్క|ಲೆಕ್ಕ|കണക്ക|হিসাব|গণনা|ਗਣਨਾ|ଗଣନା/;
  // Pass only a short-lived topic. Never forward free text or spoken credentials.
  const topics={
    emi:/\bemi\b|ई[ .]?एम[ .]?आई|ईएमआय|किस्त|हप्ता|હપ્ત|હપતા|தவணை|వాయిదా|ಕಂತು|തവണ|ഗഡു|কিস্ত|ਕਿਸ਼ਤ|ਕਿਸ਼ਤ|କିସ୍ତି/,
    transactions:/transactions?|recent payments|लेनदेन|लेन-देन|व्यवहार|ವಹಿವಾಟ|பரிவர்த்தனை|లావాదేవ|ഇടപാട|লেনদেন|લેવડદેવડ|ਲੈਣ[ -]?ਦੇਣ|କାରବାର/,
    balance:/balance|बैलेंस|बैलन्स|शिल्लक|खाते में कितने पैसे|બેલેન્સ|இருப்பு|பேலன்ஸ்|బ్యాలెన్స్|బాలెన్స్|ಬ್ಯಾಲೆನ್ಸ್|ബാലൻസ്|ব্যালেন্স|বেলেঞ্চ|বেলেন্স|কিমান টকা|ਬੈਲੇਂਸ|ବାଲାନ୍ସ/
  };
  // Use the desk's own localized examples as well as conversational variants.
  const examples=new Map();
  for(const p of Object.values(packs)){
    const [,balance,transactions]=p.suggestions.examples;
    for(const [key,text] of Object.entries({balance,transactions})){
      examples.set(text.normalize('NFC').toLowerCase().replace(/[?.।!]+$/u,''),key);
    }
  }
  function topicFor(q){
    const exact=examples.get(q.replace(/[?.।!]+$/u,''));
    if(exact)return exact;
    if(card.test(q)||/\p{N}|\bfd\b|deposit|pay now|transfer|send money|remaining|paid|overdue|outstanding|बाकी|बची|बचे/iu.test(q))return;
    const matches=Object.keys(topics).filter(key=>topics[key].test(q));
    return matches.length===1?matches[0]:null;
  }
  function handoff(topic){
    sessionStorage.removeItem('saathi-topic');
    sessionStorage.removeItem('saathi-page');
    if(topic)sessionStorage.setItem('saathi-topic',JSON.stringify({topic,lang:current(),at:Date.now()}));
  }
  root.addEventListener('click',event=>{
    const a=event.target.closest('a.option');if(a){handoff(null);JourneyStats.navigate(a.getAttribute('href'));}
  });
  window.addEventListener('pageshow',()=>handoff(null));
  function route(q){
    // Resolve only known destinations. A message can never trigger a banking action.
    if(/history|previous chat|past chat|पुरान|इतिहास|पिछली चैट|मागील|ઇતિહાસ|જૂની|வரலாறு|முந்தைய|చరిత్ర|పాత చాట్|ಇತಿಹಾಸ|ಹಿಂದಿನ|ചരിത്രം|പഴയ|ইতিহাস|আগের|আগৰ|ইতিহাস|ਪੁਰਾਣ|ਇਤਿਹਾਸ|ଇତିହାସ|ପୁରୁଣା/.test(q))return 5;
    if(/profile|edit name|प्रोफ|प्रोफ़|પ્રોફ|சுயவிவர|ప్రొఫైల్|ಪ್ರೊಫೈಲ್|പ്രൊഫൈൽ|প্রোফাইল|প্ৰফাইল|প্ৰোফাইল|ਪ੍ਰੋਫ|ପ୍ରୋଫ/.test(q))return 6;
    if(/products?|उत्पाद|उत्पादन|ઉત્પાદ|தயாரிப்பு|ఉత్పత్త|ಉತ್ಪನ್ನ|ഉൽപ്പന്ന|পণ্য|সামগ্ৰী|ਉਤਪਾਦ|ଉତ୍ପାଦ/.test(q))return 7;
    if(/faq|frequent|आम सवाल|अक्सर|वारंवार|વારંવાર|அடிக்கடி|తరచు|ಪದೇ ಪದೇ|പതിവ്|সাধারণ প্রশ্ন|সঘনাই|ਆਮ ਸਵਾਲ|ସାଧାରଣ ପ୍ରଶ୍ନ/.test(q))return 8;
    if(/support|resources|help centre|सहायता केंद्र|मदत केंद्र|સહાય|உதவி|సహాయం|ಸಹಾಯ|സഹായം|সহায়তা|সহায় কেন্দ্ৰ|ਮਦਦ|ସହାୟତା/.test(q))return 9;
    if(/wallet|approval|मंजूरी|मंज़ूरी|मंजुरी|મંજૂરી|ஒப்புதல்|ఆమోద|ಅನುಮೋದ|അനുമതി|অনুমোদন|ਮਨਜ਼ੂਰੀ|ଅନୁମୋଦନ/.test(q))return 10;
    if(/sign ?up|register|पंजी|साइन अप|नोंदणी|નોંધણી|பதிவு|నమోదు|ನೋಂದಣಿ|രജിസ്റ്റ|নিবন্ধ|পঞ্জীয়ন|ਰਜਿਸਟਰ|ପଞ୍ଜୀ/.test(q))return 4;
    if(/log ?in|sign ?in|लॉग|साइन इन|लॉगिन|લૉગ|உள்நுழை|లాగిన్|ಲಾಗಿನ್|ലോഗിൻ|লগ|ਲਾਗਇਨ|ଲଗଇନ/.test(q))return 3;
    if(examples.has(q.replace(/[?.।!]+$/u,'')))return 0;
    if(calc.test(q))return 2;
    if(Object.values(topics).some(pattern=>pattern.test(q)))return 0;
    if(card.test(q))return 1;
    if(desk.test(q)||/^(hi|hello|namaste)? ?(start|connect|बातचीत|संपर्क)$/.test(q))return 0;

    return -1;
  }
  function render(){
    const code=current(), p=packs[code], [title,help,warning]=copy[code];
    for(const id of ['reset','min','close'])$('#'+id).title=SiteUI.get(code)[id];
    host.setAttribute('aria-label','Saathi · '+p.name);
    helpers();
    host.lang=code==='mix'?'hi-Latn':code;
    $('header small').textContent=p.name;
    if(code==='en')$('h2').innerHTML='Namaste!<br>How can I <em>help?</em>';
    else $('h2').textContent=title;
    $('main>p').textContent=help;
    $('footer small:last-child').textContent=warning;
    input.placeholder=p.placeholder;
    input.setAttribute('aria-label',p.placeholder);
    $('#send').setAttribute('aria-label',p.send);
    $('#mic').title=p.mic;
    $('#mic').setAttribute('aria-label',p.mic);
    const label=code==='en'?'Ask Saathi':'Saathi · '+p.name;
    launch.setAttribute('aria-label',label);
    $('#launch span').textContent=label;
    [p.home.ctaDesk,p.home.navServices,p.home.footEmi,p.home.navSignIn,p.auth?.register||p.signup||p.home.navSignIn,
      p.history,SiteUI.get(code).edit,p.home.footProducts,p.home.footFaq,p.home.footHelp,p.cardApproval].forEach((v,i)=>actions[i][1]=v);
    $('nav').innerHTML=actions.slice(0,3).map(link).join('');
  }
  document.addEventListener('swar-language',render);
  render();
  // A pending choice lives only in this panel. Only allow known read-only topics.
  const dialogue={
    en:['Which would you like first?','Next EMI date','Cancel','Cancelled.'],
    hi:['पहले क्या देखना चाहेंगे?','अगली ईएमआई की तारीख','रद्द करें','ठीक है, रद्द कर दिया।'],
    mix:['Pehle kya dekhna hai?','Agli EMI ki date','Cancel karein','Theek hai, cancel kar diya.'],
    mr:['आधी काय पाहायचं आहे?','पुढच्या हप्त्याची तारीख','रद्द करा','ठीक आहे, रद्द केले.'],
    gu:['પહેલા શું જોવું છે?','આગલા હપ્તાની તારીખ','રદ કરો','રદ કર્યું.'],
    ta:['முதலில் எதைப் பார்க்க விரும்புகிறீர்கள்?','அடுத்த தவணை தேதி','ரத்து செய்','ரத்து செய்யப்பட்டது.'],
    te:['ముందుగా ఏది చూడాలి?','తదుపరి వాయిదా తేదీ','రద్దు చేయండి','రద్దు చేశాను.'],
    kn:['ಮೊದಲು ಏನು ನೋಡಬೇಕು?','ಮುಂದಿನ ಕಂತಿನ ದಿನಾಂಕ','ರದ್ದುಮಾಡಿ','ರದ್ದು ಮಾಡಲಾಗಿದೆ.'],
    ml:['ആദ്യം എന്താണ് കാണേണ്ടത്?','അടുത്ത ഗഡുവിന്റെ തീയതി','റദ്ദാക്കുക','റദ്ദാക്കി.'],
    bn:['আগে কোনটি দেখতে চান?','পরের কিস্তির তারিখ','বাতিল করুন','বাতিল হয়েছে।'],
    as:['আগতে কি চাব বিচাৰে?','পৰৱৰ্তী কিস্তিৰ তাৰিখ','বাতিল কৰক','বাতিল কৰা হ’ল।'],
    pa:['ਪਹਿਲਾਂ ਕੀ ਵੇਖਣਾ ਚਾਹੁੰਦੇ ਹੋ?','ਅਗਲੀ ਕਿਸ਼ਤ ਦੀ ਤਾਰੀਖ','ਰੱਦ ਕਰੋ','ਰੱਦ ਕਰ ਦਿੱਤਾ।'],
    or:['ପ୍ରଥମେ କ’ଣ ଦେଖିବେ?','ପରବର୍ତ୍ତୀ କିସ୍ତି ତାରିଖ','ବାତିଲ କରନ୍ତୁ','ବାତିଲ ହେଲା।']
  };
  const third=/^(?:3|third|three|तीसरा|teesra|तिसरा|ત્રીજું|மூன்றாவது|మూడవ|ಮೂರನೇ|മൂന്നാമത്തെ|তৃতীয়|তৃতীয়|ਤੀਜਾ|ତୃତୀୟ)$/u;
  const first=/^(?:1|one|first|pehl[ai]|pahl[ai]|पहला|पहली|पहिल[ाी]|પહેલ[ુંોી]+|முதல்|முதலாவது|మొదటి|ಮೊದಲ|ഒന്നാമത്തെ|প্রথম|প্ৰথম|ਪਹਿਲਾ|ਪਹਿਲੀ|ପ୍ରଥମ)(?: one| वाला| वाली| wala| वाली ही)?$/u;
  const second=/^(?:2|two|second|doo?sr[ai]|दूसरा|दूसरी|दुसर[ाी]|બીજ[ુંોી]+|இரண்டாவது|రెండవ|ಎರಡನೇ|രണ്ടാമത്തെ|দ্বিতীয়|দ্বিতীয়|ਦੂਜਾ|ਦੂਜੀ|ଦ୍ୱିତୀୟ)(?: one| वाला| वाली| wala)?$/u;
  const dateOnly=/^(?:due date|date|when|kab|tareekh|तारीख|कब|कधी|તારીખ|தேதி|తేదీ|ದಿನಾಂಕ|തീയതി|তারিখ|তাৰিখ|ਤਾਰੀਖ|ତାରିଖ)$/u;
  let pendingChoice;
  function clearChoices(){
    if(pendingChoice){clearTimeout(pendingChoice.timer);pendingChoice.box.remove();}
    pendingChoice=null;
  }
  function choose(key){
    stopMic();
    clearChoices();
    handoff(key==='calculator'?null:key);
    const path=actions[key==='calculator'?2:0][2];JourneyStats.navigate(path);location.assign(path);
  }
  function clarify(reply,keys,fresh=true){
    if(fresh)JourneyStats.count("clarify");
    const code=current(), [ask,emi,cancel,done]=dialogue[code];
    const [,balance,transactions]=packs[code].suggestions.examples;
    const labels={emi,calculator:actions[2][1],balance,transactions};
    const box=document.createElement('div');
    box.className='choices';
    reply.textContent=ask;
    reply.append(box);
    instruction=[ask,...keys.map(k=>labels[k])].join(' · ');
    pendingChoice={keys,box,code,timer:setTimeout(()=>{
      clearChoices();
      reply.textContent=copy[code][1];
    },120000)};
    for(const key of [...keys,'cancel']){
      const b=document.createElement('button');
      b.type='button';b.className='option';b.dataset.choice=key;
      b.textContent=key==='cancel'?cancel:labels[key];
      b.onclick=()=>{
        if(key!=='cancel')return choose(key);
        stopMic();clearChoices();instruction=reply.textContent=done;input.focus();
      };
      box.append(b);
    }
    $('main').scrollTop=$('main').scrollHeight;
  }
  document.addEventListener('swar-language',()=>{
    instruction=null;
    if(!pendingChoice)return;
    const {keys,box}=pendingChoice;
    const reply=box.parentElement;
    clearChoices();
    clarify(reply,keys,false);
  });
  window.addEventListener('pagehide',clearChoices);
  function submit(text,hint){
    const q=text.trim().normalize('NFC').toLowerCase();
    if(!q)return;
    JourneyStats.count("requests");
    const answer=q.replace(/[.!?।]+$/u,'').trim();
    if(/^(repeat|say that again|again|दोहराओ|फिर से|दोहराइए|dobara|repeat karo|पुन्हा सांगा)$/.test(answer))return repeat();
    const keys=pendingChoice?.keys||[];
    // An explicit replacement wins only for a known pending choice.
    const replacement=answer.match(/^(?:no|nahi|nahin|नहीं|नाही|actually|sorry|instead|not (?:the )?(?:first|second)(?: one)?|पहला नहीं|दूसरा नहीं)[,،\s]+(.+)$/u);
    const selected=replacement?.[1]||answer;
    const ordinal=first.test(selected)?0:second.test(selected)?1:third.test(selected)?2:-1;
    const choice=keys[ordinal]||(keys.includes('emi')&&dateOnly.test(selected)?'emi':
      keys.includes('calculator')&&/^(?:the )?(?:calculator|कैलकुलेटर|कॅल्क्युलेटर)$/u.test(selected)?'calculator':null);
    const cancel=/^(?:cancel|stop|never mind|nevermind|rehne do|रहने दो|रद्द|बस|বাতিল|বাতিল কৰক|ബാധകമല്ല|ਰੱਦ|ବାତିଲ)$/u.test(answer)||
      Object.values(dialogue).some(row=>row[2].toLowerCase().normalize('NFC')===answer);
    const code=choice||cancel?current():detect(q,hint);
    if(code!==current())instruction=null;
    clearChoices();
    // Don't retranslate the entire landing page or remeasure the demo on each message.
    if(picker.value!==code){
      picker.value=code;
      picker.dispatchEvent(new Event('change',{bubbles:true}));
    }else if(localStorage.getItem('swarsetu-call-language')!==code){
      // On a first visit the visible English default has not yet been persisted.
      localStorage.setItem('swarsetu-call-language',code);
    }
    if(!choice&&!cancel)JourneyStats.language(code);
    const secret=/\b(?:otp|cvv|mpin|pin|password)\b|ओटीपी|ओ टी पी|पिन|ઓટીપી|ওটিপি|ఓటీపీ|ಒಟಿಪಿ|ਓਟੀਪੀ|ഒടിപി|ஓடிபி|ଓଟିପି|पासवर्ड|सीवीवी/iu.test(q);
    const term=secret?(/otp|ओटीपी/.test(q)?6:0):/\bemi\b|ईएमआई/.test(q)?4:/\bfd\b|fixed deposit|एफडी/.test(q)?5:0;
    const explain=term&&/^(?:what (?:is|does)|explain|define|meaning of)|meaning|मतलब|क्या होता|क्या है|kya hai|म्हणजे|એટલે|என்றால்|అంటే|ಎಂದರೆ|എന്താണ്|মানে|ਕੀ ਹੈ|କଣ/u.test(q)&&!topics.balance.test(q)&&!/my |मेरी|मेरा|next|अगली|due|kab|कब/.test(q);
    const risk=/payment (?:i (?:never|did not|didn.t) (?:make|authori)|looks suspicious)|paise kat gaye|paise kat gye|गलत भुगतान|अनधिकृत|फसवणूक|છેતરપિંડી|மோசடி|మోసం|ವಂಚನೆ|തട്ടിപ്പ്|প্রতারণা|প্ৰৱঞ্চনা|ਧੋਖਾ|ଠକେଇ|anydesk|teamviewer|screen.?shar|shar.{0,14}screen|स्क्रीन|स्क्रिन|સ્ક્રીન|স্ক্রিন|স্ক্ৰীণ|திரை|స్క్రీన్|ಸ್ಕ್ರೀನ್|സ്ക്രീൻ|ਸਕ੍ਰੀਨ|ସ୍କ୍ରିନ|remote access|scan.*qr.*receive|suspicious|unauthori[sz]ed|unknown (?:debit|payment|transfer)|didn.t (?:make|authori)|fraud|scam|धोखा|संदिग्ध|फ्रॉड|अनजान भुगतान|ફ્રોડ|சந்தேக|అనుమాన|ಅನುಮಾನ|സംശയ|সন্দেহ|সন্দেহজনক|ਸ਼ੱਕੀ|ସନ୍ଦେହ/u.test(q);
    const requestedSecret=secret&&/ask|tell|shar|sent|call|request|maang|mang|मांग|माँग|पूछ|बताऊ|देना|बोल|\p{N}/u.test(q);
    if(risk||requestedSecret||(secret&&!explain)){
      handoff(null);
      JourneyStats.count("warnings");
      if(/\p{N}/u.test(q)){
        const masked=document.createElement('p');masked.className='user';masked.textContent='••••';log.append(masked);
      }
      note(Assistance.labels(code)[3],true);
      return;
    }
    if(explain&&!/\p{N}/u.test(q)){
      note(['EMI','FD','OTP'][term-4]+' · '+Assistance.labels(code)[term]);
      return;
    }
    if(/^(?:back|go back|previous page|वापस|पीछे|wapas|मागे)$/.test(answer)&&prior())return $('#back').click();
    if(/^(?:resume|continue|जारी रखें|पुढे सुरू ठेवा)$/.test(answer)&&Assistance.resumable())return $('#resume').click();
    if(keys.length&&Object.values(names).some(pattern=>pattern.test(q))&&route(q)<0){
      const line=document.createElement('div');line.className='reply';log.append(line);return clarify(line,keys);
    }
    const sensitive=secret||/ओटीपी|पिन|पासवर्ड|सीवीवी|(?:\p{Nd}[\s.-]*){3}|pin\b|password|otp|cvv/iu.test(q);
    const message=document.createElement('p'),reply=document.createElement('div');
    message.className='user';
    message.textContent=sensitive?'••••':text;
    reply.className='reply';
    log.append(message,reply);
    const target=route(q);
    const negative=/रद्द|मत खोल|না খুল|ખોલશો નહીં|\b(don't|dont|do not|no|mat|nahi|nahin)\b|मत |नहीं|नको|नका|નથી|નહીં|வேண்டாம்|వద్దు|ಬೇಡ|വേണ്ട| না(?:[। ]|$)|নকৰ|নোখোল|নালাগে|ਨਾ |ନାହିଁ/.test(q);
    if(sensitive||cancel||(negative&&!choice)){
      handoff(null);
      instruction=reply.textContent=sensitive?copy[code][2]:dialogue[code][3];
      $('main').scrollTop=$('main').scrollHeight;
      return;
    }
    if(choice)return choose(choice);
    if(target===0&&!card.test(q)){
      const matches=Object.keys(topics).filter(key=>topics[key].test(q));
      if(matches.length>1)return clarify(reply,matches);
      if(/^(?:emi|ईएमआई|ईएमआय|किस्त|हप्ता|હપ્તો|தவணை|వాయిదా|ಕಂತು|ഗഡു|কিস্তি|ਕਿਸ਼ਤ|କିସ୍ତି)$/u.test(answer))
        return clarify(reply,['emi','calculator']);
    }
    if(target<0&&keys.length)return clarify(reply,keys);
    if(target<0)JourneyStats.count("unsupported");
    instruction=reply.textContent=target<0?copy[code][1]:packs[code].name;
    if(target>=0)reply.insertAdjacentHTML('beforeend',link(actions[target]));
    $('main').scrollTop=$('main').scrollHeight;
    const direct=target!==2||q.length>4;
    if(target>=0&&direct){
      const url=actions[target][2];
      handoff(target===0?topicFor(q):null);
      if(['/history','/profile','/bank'].includes(url))sessionStorage.setItem('saathi-page',url);
      JourneyStats.navigate(url);location.assign(url);
    }
  }
  input.oninput=()=>$('#send').disabled=!input.value.trim();
  $('form').onsubmit=e=>{
    e.preventDefault();
    stopMic();
    const text=input.value;
    input.value='';
    input.oninput();
    submit(text);
  };
  // Only capture after a click. Stop on silence, cancellation or navigation.
  let active;
  const mic=$('#mic'),status=$('#status');
  function stopMic(){
    active?.abort();
    active=null;
    mic.setAttribute('aria-pressed','false');
    status.textContent='';
  }
  window.addEventListener('pagehide',stopMic);
  mic.onclick=async()=>{
    window.speechSynthesis?.cancel();
    if(active){active.finish?active.finish():stopMic();return;}
    const session=active=new AbortController();
    const {signal}=session;
    const p=packs[current()];
    status.textContent=p.ui.processing;
    mic.setAttribute('aria-pressed','true');
    try{
      const context=new AudioContext({sampleRate:16000});
      signal.addEventListener('abort',()=>context.close().catch(()=>{}));
      await context.resume();
      const stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}});
      const release=()=>stream.getTracks().forEach(track=>track.stop());
      if(signal.aborted){release();return;}
      signal.addEventListener('abort',release);
      const source=context.createMediaStreamSource(stream);
      const recorder=context.createScriptProcessor(512,1,1);
      const samples=new Int16Array(160000);
      // Overlap recognition with the pause. Never act on a draft. Cancel it
      // if speech resumes and allow only one speculative upload per request.
      let draft,attempted=false;
      const recognize=async(abortSignal)=>{
        const body=samples.slice(Math.max(0,first-3200),Math.min(n,last+3200));
        const res=await JourneyStats.provider('/api/saathi/listen',{method:'POST',signal:abortSignal,
          headers:{'Content-Type':'application/octet-stream','X-Guide-Language':current()},body});
        if(!res.ok)throw Error('Retry');
        return res.json();
      };
      let n=0,last=0,first=-1,voiced=0;
      status.textContent=p.ui.listen;
      await new Promise(resolve=>{
        const timeout=setTimeout(resolve,9800);
        session.finish=()=>{clearTimeout(timeout);resolve();};
        signal.addEventListener('abort',session.finish);
        recorder.onaudioprocess=event=>{
          const data=event.inputBuffer.getChannelData(0);
          let power=0;
          for(const x of data){
            power+=x*x;
            if(n<samples.length)samples[n++]=Math.max(-1,Math.min(1,x))*32767;
          }
          if(Math.sqrt(power/data.length)>.012){
            if(draft){draft.controller.abort();draft=null;}
            if(first<0)first=n-data.length;
            last=n;
            voiced+=data.length;
          }
          if(!attempted&&voiced>=3200&&n-last>=4096){
            attempted=true;
            const controller=new AbortController();
            signal.addEventListener('abort',()=>controller.abort(),{once:true});
            draft={controller,result:recognize(controller.signal).catch(()=>null)};
          }
          const quietLimit=last-first>32000?12800:9600;
          if(n>=samples.length||(voiced>=1536&&n-last>=quietLimit)||(!voiced&&n>80000))session.finish();
        };
        source.connect(recorder);
        recorder.connect(context.destination);
      });
      session.finish=null;
      recorder.disconnect();source.disconnect();release();
      if(signal.aborted)return;
      if(voiced<1536||n<3200)throw Error('No speech');
      status.textContent=p.ui.processing;
      const ended=performance.now()-(n-last)/16;
      const result=draft?await draft.result:await recognize(signal);
      if(!result)throw Error('Retry');
      const {text,language}=result;
      if(signal.aborted)return;
      JourneyStats.mark('guide',performance.now()-ended);
      stopMic();
      submit(text,language);
    }catch{
      if(!signal.aborted){stopMic();status.textContent=p.ui.again;}
    }
  };
  // Keep the composer above the software keyboard.
  const viewport=window.visualViewport;
  const fit=()=>{
    host.style.setProperty('--available', (viewport?.height||innerHeight)+'px');
    host.style.setProperty('--keyboard',Math.max(0,innerHeight-(viewport?.height||innerHeight)-(viewport?.offsetTop||0))+'px');
  };
  viewport?.addEventListener('resize',fit);
  viewport?.addEventListener('scroll',fit);
  fit();

  document.body.append(host);
})();
