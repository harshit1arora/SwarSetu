// Local preferences only. Never put free text, credentials or banking data in a journey.
const Assistance=(()=>{
 const strings={
 en:'Senior mode|Go back|Resume|Stop. Never share a code, share your screen or approve an unfamiliar payment. Contact the bank through its official help channel.|A monthly payment towards your loan, including interest and principal.|A deposit held for a fixed term at an agreed interest rate.|A one-time verification code. Never tell anyone the code.|How many instalments are left?|Start the call, then speak when you hear the greeting.',
 hi:'वरिष्ठ मोड|वापस जाएँ|जारी रखें|रुकिए। कोड न बताएँ, स्क्रीन साझा न करें और अनजान भुगतान मंज़ूर न करें। बैंक की आधिकारिक सहायता से संपर्क करें।|लोन की मासिक किस्त, जिसमें मूलधन और ब्याज शामिल हैं।|तय समय और ब्याज दर पर जमा की गई रकम।|एक बार इस्तेमाल होने वाला कोड। किसी को न बताएँ।|कितनी किस्तें बाकी हैं?|कॉल शुरू करें। अभिवादन के बाद बोलें।',
 mix:'Senior mode|Wapas|Jaari rakhein|Rukiye. Code ya screen share na karein. Unknown payment approve na karein. Bank ki official help se baat karein.|Loan ki monthly kist, jisme principal aur interest hote hain.|Tay samay aur interest rate par jama rakam.|Ek baar ka verification code. Kisi ko na batayein.|Kitni EMI baaki hain?|Call shuru karein. Greeting ke baad boliye.',
 mr:'ज्येष्ठ मोड|मागे|पुढे सुरू ठेवा|थांबा. कोड किंवा स्क्रीन शेअर करू नका. अनोळखी पेमेंट मंजूर करू नका. बँकेच्या अधिकृत मदतीशी संपर्क करा.|मुद्दल आणि व्याजासह कर्जाचा मासिक हप्ता.|ठरावीक मुदत व व्याजदराची ठेव.|एकदाच वापरायचा कोड. कोणालाही सांगू नका.|किती हप्ते बाकी आहेत?|कॉल सुरू करा. अभिवादनानंतर बोला.',
 gu:'વડીલ મોડ|પાછા જાઓ|ચાલુ રાખો|થોભો. કોડ કે સ્ક્રીન શેર ન કરો. અજાણી ચુકવણી મંજૂર ન કરો. બેંકની અધિકૃત મદદ લો.|મૂડી અને વ્યાજ સહિત લોનનો માસિક હપ્તો.|નક્કી કરેલા સમય અને વ્યાજદરે જમા રકમ.|એક વખતનો કોડ. કોઈને ન આપો.|કેટલા હપ્તા બાકી છે?|કૉલ શરૂ કરો. અભિવાદન પછી બોલો.',
 ta:'முதியோர் முறை|பின்செல்|தொடரவும்|நிறுத்துங்கள். குறியீடு அல்லது திரையைப் பகிராதீர்கள். தெரியாத கட்டணத்தை ஏற்காதீர்கள். வங்கியின் அதிகாரப்பூர்வ உதவியை நாடுங்கள்.|அசலும் வட்டியும் சேர்ந்த மாதக் கடன் தவணை.|குறிப்பிட்ட காலத்துக்கும் வட்டிக்கும் வைக்கும் வைப்பு.|ஒருமுறை பயன்படுத்தும் குறியீடு. யாரிடமும் சொல்லாதீர்கள்.|எத்தனை தவணைகள் மீதமுள்ளன?|அழைப்பைத் தொடங்குங்கள். வணக்கத்திற்குப் பிறகு பேசுங்கள்.',
 te:'వృద్ధుల మోడ్|వెనక్కి|కొనసాగించండి|ఆగండి. కోడ్ లేదా స్క్రీన్ పంచుకోవద్దు. తెలియని చెల్లింపును ఆమోదించవద్దు. బ్యాంకు అధికారిక సహాయం పొందండి.|అసలు వడ్డీ కలిపిన నెలవారీ రుణ వాయిదా.|నిర్ణీత కాలానికి వడ్డీతో జమ చేసిన సొమ్ము.|ఒకసారి వాడే కోడ్. ఎవరికీ చెప్పవద్దు.|ఎన్ని వాయిదాలు మిగిలాయి?|కాల్ ప్రారంభించండి. పలకరింపు తర్వాత మాట్లాడండి.',
 kn:'ಹಿರಿಯರ ಮೋಡ್|ಹಿಂದೆ|ಮುಂದುವರಿಸಿ|ನಿಲ್ಲಿ. ಕೋಡ್ ಅಥವಾ ಪರದೆ ಹಂಚಬೇಡಿ. ಅಪರಿಚಿತ ಪಾವತಿಗೆ ಅನುಮತಿ ನೀಡಬೇಡಿ. ಬ್ಯಾಂಕಿನ ಅಧಿಕೃತ ನೆರವು ಪಡೆಯಿರಿ.|ಅಸಲು ಮತ್ತು ಬಡ್ಡಿ ಸೇರಿರುವ ಮಾಸಿಕ ಸಾಲದ ಕಂತು.|ನಿಗದಿತ ಅವಧಿ ಮತ್ತು ಬಡ್ಡಿಯ ಠೇವಣಿ.|ಒಮ್ಮೆ ಬಳಸುವ ಕೋಡ್. ಯಾರಿಗೂ ಹೇಳಬೇಡಿ.|ಎಷ್ಟು ಕಂತುಗಳು ಉಳಿದಿವೆ?|ಕರೆ ಪ್ರಾರಂಭಿಸಿ. ವಂದನೆಯ ನಂತರ ಮಾತನಾಡಿ.',
 ml:'മുതിർന്നവർക്ക്|തിരികെ|തുടരുക|നിർത്തൂ. കോഡോ സ്ക്രീനോ പങ്കിടരുത്. അപരിചിതമായ പണമിടപാട് അനുവദിക്കരുത്. ബാങ്കിന്റെ ഔദ്യോഗിക സഹായം തേടുക.|മുതലും പലിശയും ഉൾപ്പെടുന്ന മാസ വായ്പാ ഗഡു.|നിശ്ചിത കാലത്തേക്കും പലിശയ്ക്കുമുള്ള നിക്ഷേപം.|ഒരിക്കൽ ഉപയോഗിക്കുന്ന കോഡ്. ആരോടും പറയരുത്.|എത്ര ഗഡു ബാക്കിയുണ്ട്?|കോൾ തുടങ്ങുക. അഭിവാദ്യത്തിനു ശേഷം സംസാരിക്കുക.',
 bn:'প্রবীণ মোড|ফিরুন|চালিয়ে যান|থামুন। কোড বা স্ক্রিন শেয়ার করবেন না। অচেনা পেমেন্ট অনুমোদন করবেন না। ব্যাঙ্কের সরকারি সহায়তা নিন।|আসল ও সুদসহ ঋণের মাসিক কিস্তি।|নির্দিষ্ট সময় ও সুদে রাখা আমানত।|একবারের কোড। কাউকে বলবেন না।|কত কিস্তি বাকি আছে?|কল শুরু করুন। অভিবাদনের পর বলুন।',
 as:'জ্যেষ্ঠ মোড|উভতি যাওক|অব্যাহত ৰাখক|ৰওক। ক’ড বা স্ক্ৰীণ শ্বেয়াৰ নকৰিব। অচিনাকি পেমেণ্ট অনুমোদন নকৰিব। বেংকৰ আনুষ্ঠানিক সহায় লওক।|মূলধন আৰু সুতসহ ঋণৰ মাহিলী কিস্তি।|নিৰ্দিষ্ট সময় আৰু সুতত ৰখা জমা।|এবাৰ ব্যৱহাৰৰ ক’ড। কাকো নক’ব।|কিমান কিস্তি বাকী আছে?|কল আৰম্ভ কৰক। সম্ভাষণৰ পিছত কওক।',
 pa:'ਬਜ਼ੁਰਗ ਮੋਡ|ਪਿੱਛੇ|ਜਾਰੀ ਰੱਖੋ|ਰੁਕੋ। ਕੋਡ ਜਾਂ ਸਕ੍ਰੀਨ ਸਾਂਝੀ ਨਾ ਕਰੋ। ਅਣਜਾਣ ਭੁਗਤਾਨ ਮਨਜ਼ੂਰ ਨਾ ਕਰੋ। ਬੈਂਕ ਦੀ ਅਧਿਕਾਰਤ ਮਦਦ ਲਓ।|ਮੂਲ ਰਕਮ ਤੇ ਵਿਆਜ ਸਮੇਤ ਕਰਜ਼ੇ ਦੀ ਮਹੀਨਾਵਾਰ ਕਿਸ਼ਤ।|ਤੈਅ ਸਮੇਂ ਤੇ ਵਿਆਜ ਦਰ ਵਾਲੀ ਜਮ੍ਹਾਂ ਰਕਮ।|ਇੱਕ ਵਾਰੀ ਵਰਤਣ ਵਾਲਾ ਕੋਡ। ਕਿਸੇ ਨੂੰ ਨਾ ਦੱਸੋ।|ਕਿੰਨੀਆਂ ਕਿਸ਼ਤਾਂ ਬਾਕੀ ਹਨ?|ਕਾਲ ਸ਼ੁਰੂ ਕਰੋ। ਸੁਆਗਤ ਤੋਂ ਬਾਅਦ ਬੋਲੋ।',
 or:'ବରିଷ୍ଠ ମୋଡ୍|ପଛକୁ|ଜାରି ରଖନ୍ତୁ|ରୁହନ୍ତୁ। କୋଡ୍ କିମ୍ବା ସ୍କ୍ରିନ୍ ଦିଅନ୍ତୁ ନାହିଁ। ଅଜଣା ପେମେଣ୍ଟ ମଞ୍ଜୁର କରନ୍ତୁ ନାହିଁ। ବ୍ୟାଙ୍କର ଅଧିକୃତ ସହାୟତା ନିଅନ୍ତୁ।|ମୂଳ ଓ ସୁଧ ସହ ମାସିକ ଋଣ କିସ୍ତି।|ନିର୍ଦ୍ଦିଷ୍ଟ ସମୟ ଓ ସୁଧରେ ଜମା ଅର୍ଥ।|ଥରେ ବ୍ୟବହାର ହେଉଥିବା କୋଡ୍। କାହାକୁ କୁହନ୍ତୁ ନାହିଁ।|କେତେ କିସ୍ତି ବାକି ଅଛି?|କଲ୍ ଆରମ୍ଭ କରନ୍ତୁ। ସ୍ୱାଗତ ପରେ କୁହନ୍ତୁ।'
 };
 const labels=lang=>(strings[lang]||strings.en).split('|');
 const senior=()=>localStorage.getItem('senior-mode')==='1';
 function apply(){
   document.documentElement.classList.toggle('senior',senior());
   document.dispatchEvent(new Event('senior-change'));
 }
 function toggle(){
   localStorage.setItem('senior-mode',senior()?'0':'1');apply();
 }
 function point(el){
   document.querySelectorAll('.saathi-next').forEach(x=>x.classList.remove('saathi-next'));
   if(el&&!el.hidden&&!el.disabled)el.classList.add('saathi-next');
 }
 function resumable(){
   return !!sessionStorage.getItem('swarsetu-read-topic')&&Number(sessionStorage.getItem('swarsetu-read-topic-expires'))>Date.now();
 }
 apply();
 window.addEventListener('pageshow',apply);
 window.addEventListener('pagehide',()=>{
   if(window.top===window&&location.pathname!=='/')sessionStorage.setItem('saathi-previous',location.pathname);
 });
 document.addEventListener('DOMContentLoaded',()=>{
   if(location.pathname==='/account'&&(senior()||sessionStorage.getItem('saathi-topic')||sessionStorage.getItem('saathi-page'))){
     const form=document.querySelector('#account-form');
     const guide=()=>point([...form.querySelectorAll('input,button')].find(x=>x.offsetWidth&&!x.disabled&&!x.value)||form.querySelector('[type=submit]'));
     if(form){guide();form.addEventListener('change',guide);form.addEventListener('submit',()=>setTimeout(guide,250));}
   }
 });
 return {labels,senior,toggle,point,resumable};
})();
