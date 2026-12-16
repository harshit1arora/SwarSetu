/* UI only. Never derive amounts from the caller's words or send approval from here. */
const LiveDesk=(()=>{
  const copy={
    en:'Verified|Available balance|Your loan|Next EMI|Due date|Paid|Remaining|Fixed deposit|Maturity|Interest|Card|Temporary|Permanent|Source|Call summary|Download PDF|Customer records|For a replacement, contact the bank through its official support channel.|Transactions|Credit card|Bank information|Call record · not an official bank statement|Close|Choose a card|No completed actions',
    hi:'सत्यापित|उपलब्ध शेष|आपका ऋण|अगली किस्त|देय तिथि|चुकाई गईं|शेष|सावधि जमा|परिपक्वता|ब्याज|कार्ड|अस्थायी|स्थायी|स्रोत|कॉल का सारांश|पीडीएफ डाउनलोड करें|ग्राहक रिकॉर्ड|नए कार्ड के लिए बैंक के आधिकारिक सहायता केंद्र से संपर्क करें।|लेनदेन|क्रेडिट कार्ड|बैंक की जानकारी|कॉल का विवरण · आधिकारिक बैंक स्टेटमेंट नहीं|बंद करें|कार्ड चुनें|कोई कार्रवाई पूरी नहीं हुई',
    mix:'Verified|Available balance|Aapka loan|Agli EMI|Due date|Paid|Baaki|Fixed deposit|Maturity|Interest|Card|Temporary|Permanent|Source|Call ka summary|PDF download karein|Customer records|Replacement ke liye bank ki official helpline se contact karein.|Transactions|Credit card|Bank ki jaankari|Call record · official bank statement nahi|Band karein|Card chunein|Koi action complete nahi hua',
    mr:'पडताळलेले|उपलब्ध शिल्लक|तुमचे कर्ज|पुढील हप्ता|देय तारीख|भरलेले|बाकी|मुदत ठेव|मुदतपूर्ती|व्याज|कार्ड|तात्पुरते|कायमचे|स्रोत|कॉलचा सारांश|पीडीएफ डाउनलोड करा|ग्राहक नोंदी|नवीन कार्डासाठी बँकेच्या अधिकृत मदत केंद्राशी संपर्क साधा.|व्यवहार|क्रेडिट कार्ड|बँकेची माहिती|कॉलची नोंद · अधिकृत बँक विवरणपत्र नाही|बंद करा|कार्ड निवडा|कोणतीही कृती पूर्ण झालेली नाही',
    gu:'ચકાસેલ|ઉપલબ્ધ બેલેન્સ|તમારી લોન|આગામી હપ્તો|નિયત તારીખ|ચૂકવેલા|બાકી|મુદતી થાપણ|પાકતી તારીખ|વ્યાજ|કાર્ડ|કામચલાઉ|કાયમી|સ્રોત|કૉલનો સારાંશ|પીડીએફ ડાઉનલોડ કરો|ગ્રાહક રેકોર્ડ|નવા કાર્ડ માટે બેંકના અધિકૃત સહાય કેન્દ્રનો સંપર્ક કરો.|વ્યવહારો|ક્રેડિટ કાર્ડ|બેંકની માહિતી|કૉલની નોંધ · સત્તાવાર બેંક સ્ટેટમેન્ટ નથી|બંધ કરો|કાર્ડ પસંદ કરો|કોઈ કાર્યવાહી પૂર્ણ થઈ નથી',
    ta:'சரிபார்க்கப்பட்டது|கிடைக்கும் இருப்பு|உங்கள் கடன்|அடுத்த தவணை|செலுத்தும் தேதி|செலுத்தியவை|மீதம்|நிரந்தர வைப்பு|முதிர்வு|வட்டி|அட்டை|தற்காலிகம்|நிரந்தரம்|ஆதாரம்|அழைப்புச் சுருக்கம்|PDF பதிவிறக்கு|வாடிக்கையாளர் பதிவுகள்|மாற்று அட்டைக்கு வங்கியின் அதிகாரப்பூர்வ உதவி மையத்தை அணுகவும்.|பரிவர்த்தனைகள்|கடன் அட்டை|வங்கி தகவல்|அழைப்புப் பதிவு · அதிகாரப்பூர்வ வங்கி அறிக்கை அல்ல|மூடு|அட்டையைத் தேர்ந்தெடுக்கவும்|நடவடிக்கை எதுவும் முடிக்கப்படவில்லை',
    te:'ధృవీకరించబడింది|అందుబాటులో ఉన్న నిల్వ|మీ రుణం|తదుపరి వాయిదా|గడువు తేదీ|చెల్లించినవి|మిగిలినవి|స్థిర డిపాజిట్|మెచ్యూరిటీ|వడ్డీ|కార్డు|తాత్కాలికం|శాశ్వతం|ఆధారం|కాల్ సారాంశం|PDF డౌన్‌లోడ్|కస్టమర్ రికార్డులు|కొత్త కార్డు కోసం బ్యాంకు అధికారిక సహాయ కేంద్రాన్ని సంప్రదించండి.|లావాదేవీలు|క్రెడిట్ కార్డు|బ్యాంకు సమాచారం|కాల్ రికార్డు · అధికారిక బ్యాంకు నివేదిక కాదు|మూసివేయండి|కార్డు ఎంచుకోండి|ఏ చర్యా పూర్తి కాలేదు',
    kn:'ಪರಿಶೀಲಿಸಲಾಗಿದೆ|ಲಭ್ಯವಿರುವ ಶಿಲ್ಕು|ನಿಮ್ಮ ಸಾಲ|ಮುಂದಿನ ಕಂತು|ಪಾವತಿ ದಿನಾಂಕ|ಪಾವತಿಸಿದವು|ಬಾಕಿ|ಸ್ಥಿರ ಠೇವಣಿ|ಮುಕ್ತಾಯ|ಬಡ್ಡಿ|ಕಾರ್ಡ್|ತಾತ್ಕಾಲಿಕ|ಶಾಶ್ವತ|ಮೂಲ|ಕರೆಯ ಸಾರಾಂಶ|PDF ಡೌನ್‌ಲೋಡ್|ಗ್ರಾಹಕರ ದಾಖಲೆಗಳು|ಹೊಸ ಕಾರ್ಡ್‌ಗಾಗಿ ಬ್ಯಾಂಕಿನ ಅಧಿಕೃತ ಸಹಾಯ ಕೇಂದ್ರವನ್ನು ಸಂಪರ್ಕಿಸಿ.|ವಹಿವಾಟುಗಳು|ಕ್ರೆಡಿಟ್ ಕಾರ್ಡ್|ಬ್ಯಾಂಕ್ ಮಾಹಿತಿ|ಕರೆಯ ದಾಖಲೆ · ಅಧಿಕೃತ ಬ್ಯಾಂಕ್ ಹೇಳಿಕೆಯಲ್ಲ|ಮುಚ್ಚಿ|ಕಾರ್ಡ್ ಆಯ್ಕೆಮಾಡಿ|ಯಾವುದೇ ಕ್ರಮ ಪೂರ್ಣಗೊಂಡಿಲ್ಲ',
    ml:'സ്ഥിരീകരിച്ചു|ലഭ്യമായ ബാലൻസ്|നിങ്ങളുടെ വായ്പ|അടുത്ത ഗഡു|അടയ്ക്കേണ്ട തീയതി|അടച്ചത്|ബാക്കി|സ്ഥിര നിക്ഷേപം|കാലാവധി|പലിശ|കാർഡ്|താൽക്കാലികം|സ്ഥിരം|ഉറവിടം|കോൾ സംഗ്രഹം|PDF ഡൗൺലോഡ്|ഉപഭോക്തൃ രേഖകൾ|പകരം കാർഡിന് ബാങ്കിന്റെ ഔദ്യോഗിക സഹായ കേന്ദ്രത്തിൽ ബന്ധപ്പെടുക.|ഇടപാടുകൾ|ക്രെഡിറ്റ് കാർഡ്|ബാങ്ക് വിവരങ്ങൾ|കോൾ രേഖ · ഔദ്യോഗിക ബാങ്ക് സ്റ്റേറ്റ്മെന്റ് അല്ല|അടയ്ക്കുക|കാർഡ് തിരഞ്ഞെടുക്കുക|നടപടിയൊന്നും പൂർത്തിയായിട്ടില്ല',
    bn:'যাচাই করা হয়েছে|ব্যবহারযোগ্য ব্যালেন্স|আপনার ঋণ|পরবর্তী কিস্তি|নির্ধারিত তারিখ|পরিশোধিত|বাকি|মেয়াদি আমানত|মেয়াদপূর্তি|সুদ|কার্ড|সাময়িক|স্থায়ী|উৎস|কলের সারাংশ|PDF ডাউনলোড|গ্রাহকের নথি|নতুন কার্ডের জন্য ব্যাঙ্কের সরকারি সহায়তা কেন্দ্রে যোগাযোগ করুন।|লেনদেন|ক্রেডিট কার্ড|ব্যাঙ্কের তথ্য|কলের রেকর্ড · আনুষ্ঠানিক ব্যাঙ্ক স্টেটমেন্ট নয়|বন্ধ করুন|কার্ড বাছুন|কোনও পদক্ষেপ সম্পন্ন হয়নি',
    as:'সত্যাপিত|উপলব্ধ ধনৰাশি|আপোনাৰ ঋণ|পৰৱৰ্তী কিস্তি|নিৰ্ধাৰিত তাৰিখ|পৰিশোধ কৰা|বাকী|ম্যাদী জমা|ম্যাদপূৰ্তি|সুত|কাৰ্ড|অস্থায়ী|স্থায়ী|উৎস|কলৰ সাৰাংশ|PDF ডাউনলোড|গ্ৰাহকৰ নথি|নতুন কাৰ্ডৰ বাবে বেংকৰ অনুমোদিত সহায় কেন্দ্ৰত যোগাযোগ কৰক।|লেনদেন|ক্ৰেডিট কাৰ্ড|বেংকৰ তথ্য|কলৰ নথি · আনুষ্ঠানিক বেংক বিবৃতি নহয়|বন্ধ কৰক|কাৰ্ড বাছক|কোনো পদক্ষেপ সম্পূৰ্ণ হোৱা নাই',
    pa:'ਪੁਸ਼ਟੀ ਹੋਈ|ਉਪਲਬਧ ਬਕਾਇਆ|ਤੁਹਾਡਾ ਕਰਜ਼ਾ|ਅਗਲੀ ਕਿਸ਼ਤ|ਨਿਯਤ ਮਿਤੀ|ਭਰੀਆਂ|ਬਾਕੀ|ਮਿਆਦੀ ਜਮ੍ਹਾਂ|ਮਿਆਦ ਪੂਰੀ|ਵਿਆਜ|ਕਾਰਡ|ਅਸਥਾਈ|ਸਥਾਈ|ਸਰੋਤ|ਕਾਲ ਦਾ ਸਾਰ|PDF ਡਾਊਨਲੋਡ ਕਰੋ|ਗਾਹਕ ਰਿਕਾਰਡ|ਨਵੇਂ ਕਾਰਡ ਲਈ ਬੈਂਕ ਦੇ ਅਧਿਕਾਰਤ ਸਹਾਇਤਾ ਕੇਂਦਰ ਨਾਲ ਸੰਪਰਕ ਕਰੋ।|ਲੈਣ-ਦੇਣ|ਕ੍ਰੈਡਿਟ ਕਾਰਡ|ਬੈਂਕ ਜਾਣਕਾਰੀ|ਕਾਲ ਦਾ ਰਿਕਾਰਡ · ਅਧਿਕਾਰਤ ਬੈਂਕ ਸਟੇਟਮੈਂਟ ਨਹੀਂ|ਬੰਦ ਕਰੋ|ਕਾਰਡ ਚੁਣੋ|ਕੋਈ ਕਾਰਵਾਈ ਪੂਰੀ ਨਹੀਂ ਹੋਈ',
    or:'ଯାଞ୍ଚ ହୋଇଛି|ଉପଲବ୍ଧ ବାଲାନ୍ସ|ଆପଣଙ୍କ ଋଣ|ପରବର୍ତ୍ତୀ କିସ୍ତି|ଦେୟ ତାରିଖ|ଦିଆଯାଇଛି|ବାକି|ସ୍ଥାୟୀ ଜମା|ପରିପକ୍ୱତା|ସୁଧ|କାର୍ଡ|ଅସ୍ଥାୟୀ|ସ୍ଥାୟୀ|ଉତ୍ସ|କଲ୍ ସାରାଂଶ|PDF ଡାଉନଲୋଡ୍|ଗ୍ରାହକ ରେକର୍ଡ|ନୂଆ କାର୍ଡ ପାଇଁ ବ୍ୟାଙ୍କର ଅଧିକୃତ ସହାୟତା କେନ୍ଦ୍ରକୁ ଯୋଗାଯୋଗ କରନ୍ତୁ।|କାରବାର|କ୍ରେଡିଟ୍ କାର୍ଡ|ବ୍ୟାଙ୍କ ସୂଚନା|କଲ୍ ରେକର୍ଡ · ଅଧିକୃତ ବ୍ୟାଙ୍କ ବିବରଣୀ ନୁହେଁ|ବନ୍ଦ କରନ୍ତୁ|କାର୍ଡ ବାଛନ୍ତୁ|କୌଣସି କାର୍ଯ୍ୟ ସମ୍ପୂର୍ଣ୍ଣ ହୋଇନାହିଁ'
  };
  const words=lang=>(copy[lang]||copy.en).split('|');
  function add(parent,tag,text,cls){
    const el=document.createElement(tag);
    if(text!=null)el.textContent=text;
    if(cls)el.className=cls;
    if(tag==='button')el.type='button';
    parent.append(el);
    return el;
  }

  function describe(x,lang){
    const t=words(lang),pack=SWAR_LANGUAGES[lang],ui=pack.ui;
    const date=v=>new Intl.DateTimeFormat(pack.locale,{dateStyle:'medium',timeZone:'UTC'}).format(new Date(v));
    const titles={balance:t[1],loan:t[2],fd:t[7],credit:t[19],transactions:t[18],knowledge:t[20],summary:t[14],choose:t[23],card:t[10],confirm:ui.review,pending:ui.pending,receipt:ui.receipt};
    const header=[titles[x.kind],x.suffix?'•••• '+x.suffix:null].filter(Boolean).join('   ·   ');
    const fields=[];
    if(x.balance)fields.push(x.balance);
    if(x.emi)fields.push(t[3]+'  '+x.emi);
    if(x.due)fields.push(t[4]+'  '+date(x.due));
    if(x.remaining!=null)fields.push(t[5]+' '+x.paid+' / '+(x.paid+x.remaining)+'   ·   '+t[6]+' '+x.remaining);
    if(x.deposit)fields.push(x.deposit);
    if(x.maturity)fields.push(t[8]+'  '+date(x.maturity));
    if(x.rate)fields.push(t[9]+'  '+x.rate+'%');
    if(x.text)fields.push(x.text);
    if(x.operation){
      const block=x.operation.endsWith(' block');
      fields.push(block?(x.operation==='temporary block'?t[11]:t[12])+' · '+(x.receipt?ui.blocked:ui.pending):x.operationLabel||x.operation);
      if(x.receipt)fields.push(ui.receipt+'  '+x.receipt);
      if(x.receipt&&x.operation==='permanent block')fields.push(t[17]);
    }
    if(x.at)fields.push(new Date(x.at*1000).toLocaleString(pack.locale));
    return [header,...fields];
  }
  function draw(host,items,lang,send,source){
    host.replaceChildren();host.hidden=!items?.length;
    if(host.hidden)return;
    host.lang=lang==='mix'?'hi-Latn':lang;
    const t=words(lang);
    for(const x of items){
      const tile=add(host,'article',null,'ss-tile');
      tile.dataset.kind=x.kind;
      const [header,...fields]=describe(x,lang);
      const top=add(tile,'header');
      add(top,'strong',header);
      if(!['confirm','choose','pending'].includes(x.kind))add(top,'small','✓ '+t[0]);
      fields.forEach((line,i)=>{
        add(tile,'div',line,i===0&&['balance','fd','loan'].includes(x.kind)?'ss-value':'ss-info');
        if(x.kind==='loan'&&i===1&&x.remaining!=null){
          const p=add(tile,'progress');
          p.max=x.paid+x.remaining;p.value=x.paid;p.setAttribute('aria-label',t[5]);
        }
      });
      if(x.kind==='choose'&&send){
        const row=add(tile,'div',null,'ss-options');
        for(const suffix of x.cards)add(row,'button','•••• '+suffix).onclick=()=>send(suffix);
        for(const [index,choice] of x.choices.entries())add(row,'button',t[11+index]).onclick=()=>send(choice);
      }
      if(source){
        const box=add(tile,'details');add(box,'summary',t[13]);add(box,'div',source);
      }
    }
  }
  function summary(host,id,lang,api){
    const t=words(lang);
    const box=add(host,'details',null,'ss-report');
    add(box,'summary',t[14]+'  ↗');
    box.ontoggle=async()=>{
      if(!box.open||box.dataset.loaded)return;
      box.dataset.loaded='1';
      const status=add(box,'div',SWAR_LANGUAGES[lang].ui.processing);
      try{
        const {entries}=await api('statement',{call:id});
        status.textContent=t[21];
        if(!entries.length){add(box,'p',SWAR_LANGUAGES[lang].ui.empty);return;}
        draw(add(box,'div',null,'ss-panels'),entries,lang);
        if(!entries.some(x=>x.receipt))add(box,'p',t[24]);
        const save=add(box,'button','↓ '+t[15]);
        save.onclick=async()=>{
          save.disabled=true;
          try{await pdf(entries,lang);}catch{status.textContent=SWAR_LANGUAGES[lang].ui.again;}
          finally{save.disabled=false;}
        };
      }catch{status.textContent=SWAR_LANGUAGES[lang].ui.again;delete box.dataset.loaded;}
    };
  }

  // Use the browser's Indic text shaper. Raster pages require no external font service.
  async function pdf(entries,lang){
    const t=words(lang),pages=[],canvas=document.createElement('canvas');
    canvas.width=1240;canvas.height=1754;
    const c=canvas.getContext('2d');
    const font=getComputedStyle(document.body).fontFamily;
    await document.fonts.load('30px '+font,t.join(' '));await document.fonts.ready;
    let y;
    function start(){
      c.fillStyle='#fffaf2';c.fillRect(0,0,1240,1754);
      c.fillStyle='#113a34';c.fillRect(0,0,1240,214);
      c.fillStyle='#ffbe82';c.font='bold 34px sans-serif';c.fillText('SwarSetu',72,76);
      c.fillStyle='white';c.font='bold 48px '+font;c.fillText(t[14],72,155);
      c.font='26px sans-serif';c.fillText(String(pages.length+1),1120,76);
      c.font='25px '+font;c.fillStyle='#35534c';c.fillText(t[21],72,1680,1090);y=280;
    }
    function flush(){pages.push(Uint8Array.from(atob(canvas.toDataURL('image/jpeg',.94).split(',')[1]),v=>v.charCodeAt(0)));}
    start();
    for(const item of entries){
      const lines=describe(item,lang);
      if(y+lines.length*58+60>1610){flush();start();}
      c.fillStyle='#d4c7b3';c.fillRect(72,y-34,1090,2);
      for(const [i,line] of lines.entries()){
        c.font=(i?'31px ':'bold 33px ')+font;c.fillStyle=i?'#192a2a':'#984012';
        c.fillText(line,72,y+18,1090);y+=58;
      }
      y+=48;
    }
    flush();
    const parts=[],pos=[0],encoder=new TextEncoder();
    let size=0;
    function put(a){const b=typeof a==='string'?encoder.encode(a):a;parts.push(b);size+=b.length;}
    function obj(n,body){pos[n]=size;put(n+' 0 obj\n'+body+'\nendobj\n');}
    put('%PDF-1.4\n');obj(1,'<< /Type /Catalog /Pages 2 0 R >>');
    obj(2,'<< /Type /Pages /Count '+pages.length+' /Kids ['+pages.map((_,i)=>(3+3*i)+' 0 R').join(' ')+'] >>');
    pages.forEach((image,i)=>{
      const n=3+i*3;
      obj(n,'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /XObject << /Img '+(n+2)+' 0 R >> >> /Contents '+(n+1)+' 0 R >>');
      const commands='q 595 0 0 842 0 0 cm /Img Do Q\n';
      obj(n+1,'<< /Length '+commands.length+' >>\nstream\n'+commands+'endstream');
      pos[n+2]=size;put((n+2)+' 0 obj\n<< /Type /XObject /Subtype /Image /Width 1240 /Height 1754 /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length '+image.length+' >>\nstream\n');
      put(image);put('\nendstream\nendobj\n');
    });
    const offset=size;
    put('xref\n0 '+pos.length+'\n0000000000 65535 f \n');
    for(const p of pos.slice(1))put(String(p).padStart(10,'0')+' 00000 n \n');
    put('trailer\n<< /Size '+pos.length+' /Root 1 0 R >>\nstartxref\n'+offset+'\n%%EOF\n');
    const link=document.createElement('a');link.href=URL.createObjectURL(new Blob(parts,{type:'application/pdf'}));
    link.download='SwarSetu-'+lang+'.pdf';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),10000);
  }
  return {draw,summary,closeLabel:lang=>words(lang)[22]};
})();
