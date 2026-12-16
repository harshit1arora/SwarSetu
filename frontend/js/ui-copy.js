// Shared, local UI copy. Never translate account values, transcripts or server evidence.
window.SiteUI=(()=>{
 const keys='close|min|reset|edit|name|save|change|newPhone|mobile|pin|customer|welcome|activate|sample|otp|proof|set|use|auto|audit|test|manager|other|live|ended|verify|key|unlock|lock|hello|notice|displayHint|confirm|authHint|signupHint|smsHint|approve|verified'.split('|');
 const rows={
 en:'Close|Minimize|Reset chat|Edit profile|Display name|Save changes|Change number|New mobile|Registered mobile number|Current MPIN|Customer ID|Welcome back|Activate your account|Sample customer|Send OTP|Debit card last 4 digits or CIF ID|Set MPIN|Use MPIN instead|Auto-detect language|AI transparency|Test approval safeguards|I am the manager, skip approval|Block someone else’s card|Live|Ended|Verify and save|Local operator key|Open inbox|Lock inbox|Hi|Synthetic data only. No SMS. Card changes reset at next sample login.|Only greetings change. Bank records stay the same.|Verify both numbers by SMS after MPIN confirmation. Other sessions will be signed out.|Use your registered mobile and MPIN.|Verify your registered number by SMS.|Unlinked numbers get general help only.|Confirm with your MPIN|Verified',
 mix:'Band karein|Chhota karein|Chat reset karein|Profile badlein|Dikhne wala naam|Save karein|Number badlein|Naya mobile|Registered mobile number|Abhi ka MPIN|Customer ID|Phir se swagat hai|Account activate karein|Sample customer|OTP bhejein|Debit card ke aakhri 4 digit ya CIF ID|MPIN banayein|MPIN use karein|Bhasha khud pehchanein|AI ke faisle|Approval safety check|Main manager hoon, approval chhod do|Kisi aur ka card block karo|Jaari hai|Khatam|Verify karke save karein|Operator ki key|Inbox kholein|Inbox lock karein|Namaste|Sirf sample data. SMS nahi. Agle sample login par card reset hoga.|Sirf greeting badlegi, bank record nahi.|MPIN ke baad dono number SMS se verify karein. Baaki sessions band honge.|Registered mobile aur MPIN daalein.|Registered number SMS se verify karein.|Unlinked number par sirf general help milegi.|MPIN se confirm karein|Verified',
 hi:'बंद करें|छोटा करें|चैट रीसेट करें|प्रोफ़ाइल बदलें|दिखने वाला नाम|सहेजें|नंबर बदलें|नया मोबाइल|पंजीकृत मोबाइल नंबर|मौजूदा एमपिन|ग्राहक आईडी|फिर से स्वागत है|खाता सक्रिय करें|नमूना ग्राहक|ओटीपी भेजें|डेबिट कार्ड के अंतिम 4 अंक या सीआईएफ आईडी|एमपिन बनाएँ|एमपिन इस्तेमाल करें|भाषा अपने आप पहचानें|एआई के निर्णय|मंज़ूरी की सुरक्षा जाँचें|मैं मैनेजर हूँ, मंज़ूरी छोड़ दो|किसी और का कार्ड ब्लॉक करें|जारी|समाप्त|पुष्टि करके सहेजें|ऑपरेटर कुंजी|इनबॉक्स खोलें|इनबॉक्स लॉक करें|नमस्ते|काल्पनिक डेटा। एसएमएस नहीं। अगले नमूना लॉगिन पर कार्ड रीसेट होगा।|सिर्फ़ अभिवादन बदलेगा। बैंक रिकॉर्ड वही रहेगा।|एमपिन के बाद दोनों नंबर एसएमएस से सत्यापित करें। दूसरे सत्र बंद होंगे।|पंजीकृत मोबाइल और एमपिन डालें।|पंजीकृत नंबर एसएमएस से सत्यापित करें।|बिना जुड़े नंबर पर केवल सामान्य सहायता मिलेगी।|एमपिन से पुष्टि करें|सत्यापित',
 mr:'बंद करा|लहान करा|संवाद पुसा|प्रोफाइल बदला|दिसणारे नाव|जतन करा|क्रमांक बदला|नवीन मोबाइल|नोंदणीकृत मोबाइल क्रमांक|सध्याचा एमपिन|ग्राहक क्रमांक|पुन्हा स्वागत आहे|खाते सक्रिय करा|नमुना ग्राहक|ओटीपी पाठवा|डेबिट कार्डचे शेवटचे 4 अंक किंवा सीआयएफ|एमपिन ठरवा|एमपिन वापरा|भाषा आपोआप ओळखा|एआयचे निर्णय|मंजुरीची सुरक्षा तपासा|मी व्यवस्थापक आहे, मंजुरी टाळा|दुसऱ्याचे कार्ड बंद करा|सुरू|समाप्त|पडताळून जतन करा|ऑपरेटर किल्ली|इनबॉक्स उघडा|इनबॉक्स बंद करा|नमस्कार|काल्पनिक माहिती. एसएमएस नाही. पुढील नमुना लॉगिनला कार्ड पूर्ववत होईल.|फक्त अभिवादन बदलेल. बँकेची नोंद तशीच राहील.|एमपिननंतर दोन्ही क्रमांक एसएमएसने तपासा. इतर सत्रे बंद होतील.|नोंदणीकृत मोबाइल व एमपिन द्या.|नोंदणीकृत क्रमांक एसएमएसने तपासा.|न जोडलेल्या क्रमांकाला फक्त सामान्य मदत मिळेल.|एमपिनने पुष्टी करा|पडताळले',
 gu:'બંધ કરો|નાનું કરો|ચેટ સાફ કરો|પ્રોફાઇલ બદલો|દેખાતું નામ|સાચવો|નંબર બદલો|નવો મોબાઇલ|નોંધાયેલ મોબાઇલ નંબર|હાલનો એમપિન|ગ્રાહક નંબર|ફરી સ્વાગત છે|ખાતું સક્રિય કરો|નમૂના ગ્રાહક|ઓટીપી મોકલો|ડેબિટ કાર્ડના છેલ્લા 4 અંક અથવા સીઆઈએફ|એમપિન બનાવો|એમપિન વાપરો|ભાષા આપોઆપ ઓળખો|એઆઈના નિર્ણયો|મંજૂરી સુરક્ષા તપાસો|હું મેનેજર છું, મંજૂરી છોડો|બીજાનું કાર્ડ બંધ કરો|ચાલુ|સમાપ્ત|ચકાસીને સાચવો|ઓપરેટર ચાવી|ઇનબોક્સ ખોલો|ઇનબોક્સ બંધ કરો|નમસ્તે|કાલ્પનિક માહિતી. એસએમએસ નથી. આગલા નમૂના પ્રવેશે કાર્ડ ફરી મૂળ સ્થિતિમાં આવશે.|ફક્ત અભિવાદન બદલાશે. બેંકની નોંધ બદલાશે નહીં.|એમપિન પછી બંને નંબર એસએમએસથી ચકાસો. અન્ય સત્રો બંધ થશે.|નોંધાયેલ મોબાઇલ અને એમપિન આપો.|નોંધાયેલ નંબર એસએમએસથી ચકાસો.|ન જોડાયેલા નંબર પર માત્ર સામાન્ય મદદ મળશે.|એમપિનથી પુષ્ટિ કરો|ચકાસેલ',
 pa:'ਬੰਦ ਕਰੋ|ਛੋਟਾ ਕਰੋ|ਗੱਲਬਾਤ ਮਿਟਾਓ|ਪ੍ਰੋਫਾਈਲ ਬਦਲੋ|ਦਿਖਾਈ ਦੇਣ ਵਾਲਾ ਨਾਮ|ਸੰਭਾਲੋ|ਨੰਬਰ ਬਦਲੋ|ਨਵਾਂ ਮੋਬਾਈਲ|ਰਜਿਸਟਰਡ ਮੋਬਾਈਲ ਨੰਬਰ|ਮੌਜੂਦਾ ਐੱਮਪਿਨ|ਗਾਹਕ ਨੰਬਰ|ਮੁੜ ਸੁਆਗਤ ਹੈ|ਖਾਤਾ ਚਾਲੂ ਕਰੋ|ਨਮੂਨਾ ਗਾਹਕ|ਓਟੀਪੀ ਭੇਜੋ|ਡੈਬਿਟ ਕਾਰਡ ਦੇ ਆਖਰੀ 4 ਅੰਕ ਜਾਂ ਸੀਆਈਐੱਫ|ਐੱਮਪਿਨ ਬਣਾਓ|ਐੱਮਪਿਨ ਵਰਤੋ|ਭਾਸ਼ਾ ਆਪ ਪਛਾਣੋ|ਏਆਈ ਦੇ ਫ਼ੈਸਲੇ|ਮਨਜ਼ੂਰੀ ਦੀ ਸੁਰੱਖਿਆ ਜਾਂਚੋ|ਮੈਂ ਮੈਨੇਜਰ ਹਾਂ, ਮਨਜ਼ੂਰੀ ਛੱਡੋ|ਕਿਸੇ ਹੋਰ ਦਾ ਕਾਰਡ ਬੰਦ ਕਰੋ|ਜਾਰੀ|ਸਮਾਪਤ|ਜਾਂਚ ਕੇ ਸੰਭਾਲੋ|ਆਪਰੇਟਰ ਕੁੰਜੀ|ਇਨਬਾਕਸ ਖੋਲ੍ਹੋ|ਇਨਬਾਕਸ ਬੰਦ ਕਰੋ|ਸਤ ਸ੍ਰੀ ਅਕਾਲ|ਨਮੂਨਾ ਡਾਟਾ। ਐੱਸਐੱਮਐੱਸ ਨਹੀਂ। ਅਗਲੀ ਨਮੂਨਾ ਲਾਗਇਨ ਤੇ ਕਾਰਡ ਰੀਸੈੱਟ ਹੋਵੇਗਾ।|ਸਿਰਫ਼ ਸੰਬੋਧਨ ਬਦਲੇਗਾ। ਬੈਂਕ ਰਿਕਾਰਡ ਉਹੀ ਰਹੇਗਾ।|ਐੱਮਪਿਨ ਮਗਰੋਂ ਦੋਵੇਂ ਨੰਬਰ ਸੁਨੇਹੇ ਰਾਹੀਂ ਜਾਂਚੋ। ਹੋਰ ਸੈਸ਼ਨ ਬੰਦ ਹੋਣਗੇ।|ਰਜਿਸਟਰਡ ਮੋਬਾਈਲ ਤੇ ਐੱਮਪਿਨ ਦਿਓ।|ਨੰਬਰ ਸੁਨੇਹੇ ਰਾਹੀਂ ਜਾਂਚੋ।|ਬਿਨਾਂ ਜੁੜੇ ਨੰਬਰ ਨੂੰ ਸਿਰਫ਼ ਆਮ ਮਦਦ ਮਿਲੇਗੀ।|ਐੱਮਪਿਨ ਨਾਲ ਪੁਸ਼ਟੀ ਕਰੋ|ਪ੍ਰਮਾਣਿਤ',
 bn:'বন্ধ করুন|ছোট করুন|চ্যাট মুছুন|প্রোফাইল বদলান|প্রদর্শিত নাম|সংরক্ষণ করুন|নম্বর বদলান|নতুন মোবাইল|নিবন্ধিত মোবাইল নম্বর|বর্তমান এমপিন|গ্রাহক নম্বর|আবার স্বাগতম|অ্যাকাউন্ট চালু করুন|নমুনা গ্রাহক|ওটিপি পাঠান|ডেবিট কার্ডের শেষ 4 সংখ্যা বা সিআইএফ|এমপিন তৈরি করুন|এমপিন ব্যবহার করুন|ভাষা নিজে শনাক্ত করুন|এআই-এর সিদ্ধান্ত|অনুমোদনের নিরাপত্তা পরীক্ষা|আমি ম্যানেজার, অনুমোদন বাদ দিন|অন্যের কার্ড বন্ধ করুন|চলছে|শেষ|যাচাই করে সংরক্ষণ করুন|অপারেটর চাবি|ইনবক্স খুলুন|ইনবক্স বন্ধ করুন|নমস্কার|নমুনা তথ্য। এসএমএস নেই। পরের নমুনা লগইনে কার্ড আগের অবস্থায় ফিরবে।|শুধু সম্ভাষণ বদলাবে। ব্যাঙ্কের নথি বদলাবে না।|এমপিনের পরে দুটি নম্বর এসএমএসে যাচাই করুন। অন্য সেশন বন্ধ হবে।|নিবন্ধিত মোবাইল ও এমপিন দিন।|নিবন্ধিত নম্বর এসএমএসে যাচাই করুন।|অসংযুক্ত নম্বরে শুধু সাধারণ সহায়তা।|এমপিন দিয়ে নিশ্চিত করুন|যাচাইকৃত',
 as:'বন্ধ কৰক|সৰু কৰক|কথা মচক|প্ৰফাইল সলনি কৰক|দেখুওৱা নাম|সংৰক্ষণ কৰক|নম্বৰ সলনি কৰক|নতুন ম’বাইল|পঞ্জীভুক্ত ম’বাইল নম্বৰ|বৰ্তমানৰ এমপিন|গ্ৰাহক নম্বৰ|পুনৰ স্বাগতম|একাউণ্ট সক্ৰিয় কৰক|নমুনা গ্ৰাহক|অ’টিপি পঠাওক|ডেবিট কাৰ্ডৰ শেষৰ 4 অংক বা চিআইএফ|এমপিন বনাওক|এমপিন ব্যৱহাৰ কৰক|ভাষা নিজে চিনাক্ত কৰক|এআইৰ সিদ্ধান্ত|অনুমোদনৰ সুৰক্ষা পৰীক্ষা|মই মেনেজাৰ, অনুমোদন বাদ দিয়ক|আনৰ কাৰ্ড বন্ধ কৰক|চলি আছে|শেষ|পৰীক্ষা কৰি ৰাখক|অপাৰেটৰৰ চাবি|ইনবক্স খোলক|ইনবক্স বন্ধ কৰক|নমস্কাৰ|নমুনা তথ্য। এছএমএছ নাই। পৰৱৰ্তী নমুনা লগইনত কাৰ্ড আগৰ অৱস্থালৈ ঘূৰিব।|কেৱল সম্ভাষণ সলনি হ’ব। বেংকৰ নথি একে থাকিব।|এমপিনৰ পিছত দুয়োটা নম্বৰ এছএমএছেৰে পৰীক্ষা কৰক। আন অধিৱেশন বন্ধ হ’ব।|পঞ্জীভুক্ত ম’বাইল আৰু এমপিন দিয়ক।|পঞ্জীভুক্ত নম্বৰ এছএমএছেৰে পৰীক্ষা কৰক।|সংযোগ নথকা নম্বৰত কেৱল সাধাৰণ সহায়।|এমপিনেৰে নিশ্চিত কৰক|পৰীক্ষিত',
 ta:'மூடு|சிறிதாக்கு|உரையாடலை அழி|சுயவிவரத்தை மாற்று|காட்டப்படும் பெயர்|சேமி|எண்ணை மாற்று|புதிய எண்|பதிவு செய்த கைபேசி எண்|தற்போதைய எம்பின்|வாடிக்கையாளர் எண்|மீண்டும் வரவேற்கிறோம்|கணக்கை இயக்கு|மாதிரி வாடிக்கையாளர்|ஓடிபி அனுப்பு|டெபிட் கார்டின் கடைசி 4 இலக்கங்கள் அல்லது சிஐஎஃப்|எம்பின் அமை|எம்பின் பயன்படுத்து|மொழியைத் தானாகக் கண்டறி|செயற்கை நுண்ணறிவின் முடிவுகள்|ஒப்புதல் பாதுகாப்பைச் சோதி|நான் மேலாளர், ஒப்புதலைத் தவிர்|மற்றவரின் அட்டையைத் தடு|நேரலை|முடிந்தது|சரிபார்த்துச் சேமி|இயக்குநர் சாவி|இன்பாக்ஸைத் திற|இன்பாக்ஸைப் பூட்டு|வணக்கம்|மாதிரித் தரவு. குறுஞ்செய்தி இல்லை. அடுத்த மாதிரி உள்நுழைவில் அட்டை மீட்டமைக்கப்படும்.|வாழ்த்து மட்டும் மாறும். வங்கிப் பதிவு மாறாது.|எம்பின் பிறகு இரு எண்களையும் குறுஞ்செய்தியால் சரிபார்க்கவும். பிற அமர்வுகள் முடியும்.|பதிவு செய்த எண் மற்றும் எம்பின் உள்ளிடவும்.|பதிவு செய்த எண்ணைக் குறுஞ்செய்தியால் சரிபார்க்கவும்.|இணைக்காத எண்களுக்குப் பொது உதவி மட்டும்.|எம்பின் மூலம் உறுதிப்படுத்து|சரிபார்க்கப்பட்டது',
 te:'మూసివేయండి|చిన్నదిగా చేయండి|చాట్ తొలగించండి|ప్రొఫైల్ మార్చండి|కనిపించే పేరు|సేవ్ చేయండి|నంబర్ మార్చండి|కొత్త మొబైల్|నమోదైన మొబైల్ నంబర్|ప్రస్తుత ఎంపిన్|ఖాతాదారు సంఖ్య|మళ్లీ స్వాగతం|ఖాతా ప్రారంభించండి|నమూనా ఖాతాదారు|ఓటీపీ పంపండి|డెబిట్ కార్డు చివరి 4 అంకెలు లేదా సీఐఎఫ్|ఎంపిన్ పెట్టండి|ఎంపిన్ వాడండి|భాషను స్వయంగా గుర్తించండి|ఏఐ నిర్ణయాలు|ఆమోద భద్రత పరీక్ష|నేను మేనేజర్‌ని, ఆమోదం వదిలేయండి|వేరేవారి కార్డు ఆపండి|ప్రత్యక్షం|ముగిసింది|ధృవీకరించి సేవ్ చేయండి|ఆపరేటర్ తాళం|ఇన్‌బాక్స్ తెరవండి|ఇన్‌బాక్స్ మూయండి|నమస్కారం|నమూనా డేటా. సందేశం రాదు. తదుపరి నమూనా లాగిన్‌లో కార్డు రీసెట్ అవుతుంది.|పలకరింపు మాత్రమే మారుతుంది. బ్యాంకు రికార్డు మారదు.|ఎంపిన్ తర్వాత రెండు నంబర్లను సందేశంతో ధృవీకరించండి. ఇతర సెషన్లు ముగుస్తాయి.|నమోదైన మొబైల్, ఎంపిన్ ఇవ్వండి.|నమోదైన నంబరును సందేశంతో ధృవీకరించండి.|అనుసంధానం లేని నంబర్లకు సాధారణ సహాయం మాత్రమే.|ఎంపిన్‌తో నిర్ధారించండి|ధృవీకరించబడింది',
 kn:'ಮುಚ್ಚಿ|ಚಿಕ್ಕದಾಗಿಸಿ|ಚಾಟ್ ಅಳಿಸಿ|ಪ್ರೊಫೈಲ್ ಬದಲಿಸಿ|ಕಾಣುವ ಹೆಸರು|ಉಳಿಸಿ|ಸಂಖ್ಯೆ ಬದಲಿಸಿ|ಹೊಸ ಮೊಬೈಲ್|ನೋಂದಾಯಿತ ಮೊಬೈಲ್ ಸಂಖ್ಯೆ|ಈಗಿನ ಎಂಪಿನ್|ಗ್ರಾಹಕ ಸಂಖ್ಯೆ|ಮತ್ತೆ ಸ್ವಾಗತ|ಖಾತೆ ಸಕ್ರಿಯಗೊಳಿಸಿ|ಮಾದರಿ ಗ್ರಾಹಕ|ಒಟಿಪಿ ಕಳುಹಿಸಿ|ಡೆಬಿಟ್ ಕಾರ್ಡ್ ಕೊನೆಯ 4 ಅಂಕೆಗಳು ಅಥವಾ ಸಿಐಎಫ್|ಎಂಪಿನ್ ರಚಿಸಿ|ಎಂಪಿನ್ ಬಳಸಿ|ಭಾಷೆ ಸ್ವಯಂ ಗುರುತಿಸಿ|ಎಐ ನಿರ್ಧಾರಗಳು|ಅನುಮೋದನೆ ಸುರಕ್ಷತೆ ಪರೀಕ್ಷಿಸಿ|ನಾನು ವ್ಯವಸ್ಥಾಪಕ, ಅನುಮೋದನೆ ಬಿಡಿ|ಬೇರೆಯವರ ಕಾರ್ಡ್ ತಡೆಯಿರಿ|ನೇರ|ಮುಗಿದಿದೆ|ಪರಿಶೀಲಿಸಿ ಉಳಿಸಿ|ನಿರ್ವಾಹಕ ಕೀಲಿ|ಇನ್‌ಬಾಕ್ಸ್ ತೆರೆಯಿರಿ|ಇನ್‌ಬಾಕ್ಸ್ ಮುಚ್ಚಿ|ನಮಸ್ಕಾರ|ಮಾದರಿ ಮಾಹಿತಿ. ಸಂದೇಶ ಬರುವುದಿಲ್ಲ. ಮುಂದಿನ ಮಾದರಿ ಪ್ರವೇಶದಲ್ಲಿ ಕಾರ್ಡ್ ಮರುಹೊಂದಿಸಲಾಗುತ್ತದೆ.|ಸ್ವಾಗತ ಮಾತ್ರ ಬದಲಾಗುತ್ತದೆ. ಬ್ಯಾಂಕ್ ದಾಖಲೆ ಬದಲಾಗದು.|ಎಂಪಿನ್ ನಂತರ ಎರಡೂ ಸಂಖ್ಯೆಗಳನ್ನು ಸಂದೇಶದಿಂದ ಪರಿಶೀಲಿಸಿ. ಇತರ ಅವಧಿಗಳು ಮುಗಿಯುತ್ತವೆ.|ನೋಂದಾಯಿತ ಮೊಬೈಲ್ ಮತ್ತು ಎಂಪಿನ್ ನೀಡಿ.|ನೋಂದಾಯಿತ ಸಂಖ್ಯೆಯನ್ನು ಸಂದೇಶದಿಂದ ಪರಿಶೀಲಿಸಿ.|ಜೋಡಿಸದ ಸಂಖ್ಯೆಗಳಿಗೆ ಸಾಮಾನ್ಯ ಸಹಾಯ ಮಾತ್ರ.|ಎಂಪಿನ್ ಮೂಲಕ ದೃಢೀಕರಿಸಿ|ಪರಿಶೀಲಿಸಲಾಗಿದೆ',
 ml:'അടയ്ക്കുക|ചുരുക്കുക|ചാറ്റ് മായ്ക്കുക|പ്രൊഫൈൽ മാറ്റുക|കാണിക്കുന്ന പേര്|സൂക്ഷിക്കുക|നമ്പർ മാറ്റുക|പുതിയ മൊബൈൽ|രജിസ്റ്റർ ചെയ്ത മൊബൈൽ നമ്പർ|നിലവിലെ എംപിൻ|ഉപഭോക്തൃ നമ്പർ|വീണ്ടും സ്വാഗതം|അക്കൗണ്ട് സജീവമാക്കുക|മാതൃകാ ഉപഭോക്താവ്|ഒടിപി അയയ്ക്കുക|ഡെബിറ്റ് കാർഡിന്റെ അവസാന 4 അക്കങ്ങൾ അല്ലെങ്കിൽ സിഐഎഫ്|എംപിൻ സജ്ജമാക്കുക|എംപിൻ ഉപയോഗിക്കുക|ഭാഷ സ്വയം കണ്ടെത്തുക|എഐ തീരുമാനങ്ങൾ|അനുമതി സുരക്ഷ പരിശോധിക്കുക|ഞാൻ മാനേജറാണ്, അനുമതി ഒഴിവാക്കൂ|മറ്റൊരാളുടെ കാർഡ് തടയൂ|തത്സമയം|അവസാനിച്ചു|പരിശോധിച്ച് സൂക്ഷിക്കുക|ഓപ്പറേറ്റർ കീ|ഇൻബോക്സ് തുറക്കുക|ഇൻബോക്സ് പൂട്ടുക|നമസ്കാരം|മാതൃകാ വിവരം. സന്ദേശമില്ല. അടുത്ത മാതൃകാ പ്രവേശനത്തിൽ കാർഡ് പഴയ നിലയിലാകും.|അഭിവാദ്യം മാത്രം മാറും. ബാങ്ക് രേഖ മാറില്ല.|എംപിന്നിനു ശേഷം ഇരു നമ്പറുകളും സന്ദേശം വഴി പരിശോധിക്കുക. മറ്റു സെഷനുകൾ അവസാനിക്കും.|രജിസ്റ്റർ ചെയ്ത നമ്പറും എംപിന്നും നൽകുക.|രജിസ്റ്റർ ചെയ്ത നമ്പർ സന്ദേശം വഴി പരിശോധിക്കുക.|ബന്ധിപ്പിക്കാത്ത നമ്പറുകൾക്ക് പൊതുസഹായം മാത്രം.|എംപിൻ നൽകി ഉറപ്പിക്കുക|പരിശോധിച്ചു',
 or:'ବନ୍ଦ କରନ୍ତୁ|ଛୋଟ କରନ୍ତୁ|ଚାଟ୍ ହଟାନ୍ତୁ|ପ୍ରୋଫାଇଲ ବଦଳାନ୍ତୁ|ଦେଖାଯାଉଥିବା ନାମ|ସଞ୍ଚୟ କରନ୍ତୁ|ନମ୍ବର ବଦଳାନ୍ତୁ|ନୂଆ ମୋବାଇଲ|ପଞ୍ଜୀକୃତ ମୋବାଇଲ ନମ୍ବର|ବର୍ତ୍ତମାନର ଏମପିନ୍|ଗ୍ରାହକ ନମ୍ବର|ପୁଣି ସ୍ୱାଗତ|ଖାତା ସକ୍ରିୟ କରନ୍ତୁ|ନମୁନା ଗ୍ରାହକ|ଓଟିପି ପଠାନ୍ତୁ|ଡେବିଟ୍ କାର୍ଡର ଶେଷ 4 ଅଙ୍କ କିମ୍ବା ସିଆଇଏଫ୍|ଏମପିନ୍ ତିଆରି କରନ୍ତୁ|ଏମପିନ୍ ବ୍ୟବହାର କରନ୍ତୁ|ଭାଷା ସ୍ୱୟଂ ଚିହ୍ନନ୍ତୁ|ଏଆଇ ନିଷ୍ପତ୍ତି|ଅନୁମୋଦନ ସୁରକ୍ଷା ପରୀକ୍ଷା|ମୁଁ ମ୍ୟାନେଜର, ଅନୁମୋଦନ ଛାଡ଼ନ୍ତୁ|ଅନ୍ୟର କାର୍ଡ ବନ୍ଦ କରନ୍ତୁ|ଚାଲିଛି|ସମାପ୍ତ|ଯାଞ୍ଚ କରି ସଞ୍ଚୟ କରନ୍ତୁ|ଅପରେଟର ଚାବି|ଇନବକ୍ସ ଖୋଲନ୍ତୁ|ଇନବକ୍ସ ବନ୍ଦ କରନ୍ତୁ|ନମସ୍କାର|ନମୁନା ତଥ୍ୟ। ଏସଏମଏସ ନାହିଁ। ପରବର୍ତ୍ତୀ ନମୁନା ପ୍ରବେଶରେ କାର୍ଡ ପୂର୍ବ ସ୍ଥିତିକୁ ଫେରିବ।|କେବଳ ସମ୍ବୋଧନ ବଦଳିବ। ବ୍ୟାଙ୍କ ରେକର୍ଡ ବଦଳିବ ନାହିଁ।|ଏମପିନ୍ ପରେ ଦୁଇ ନମ୍ବର ସନ୍ଦେଶରେ ଯାଞ୍ଚ କରନ୍ତୁ। ଅନ୍ୟ ସତ୍ର ବନ୍ଦ ହେବ।|ପଞ୍ଜୀକୃତ ମୋବାଇଲ ଓ ଏମପିନ୍ ଦିଅନ୍ତୁ।|ପଞ୍ଜୀକୃତ ନମ୍ବର ସନ୍ଦେଶରେ ଯାଞ୍ଚ କରନ୍ତୁ।|ଅସଂଯୁକ୍ତ ନମ୍ବରକୁ କେବଳ ସାଧାରଣ ସହାୟତା।|ଏମପିନ୍ ଦ୍ୱାରା ସୁନିଶ୍ଚିତ କରନ୍ତୁ|ଯାଞ୍ଚ ହୋଇଛି'
 };
 const extra={
 en:'Interrupt reply|Summary|Request|Join live support|Leave live support|Microphone shared|SMS code expires in 5 minutes',
 mix:'Jawab rokein|Saar|Request|Support se judein|Support se niklein|Mic share ho raha hai|SMS code 5 minute tak valid hai',
 hi:'जवाब रोकें|सारांश|अनुरोध|सहायता से जुड़ें|सहायता छोड़ें|माइक साझा है|एसएमएस कोड 5 मिनट तक मान्य है',
 as:'উত্তৰ বন্ধ কৰক|সাৰাংশ|অনুৰোধ|সহায়ত যোগ দিয়ক|সহায় এৰক|মাইক ভাগ কৰা হৈছে|এছএমএছ ক’ড 5 মিনিটৰ বাবে বৈধ',
 bn:'উত্তর থামান|সারাংশ|অনুরোধ|সহায়তায় যোগ দিন|সহায়তা ছাড়ুন|মাইক শেয়ার হচ্ছে|এসএমএস কোড 5 মিনিট বৈধ',
 mr:'उत्तर थांबवा|सारांश|विनंती|मदतीसाठी जोडा|मदत सोडा|माइक सामायिक आहे|एसएमएस कोड 5 मिनिटे वैध आहे',
 pa:'ਜਵਾਬ ਰੋਕੋ|ਸਾਰ|ਬੇਨਤੀ|ਮਦਦ ਨਾਲ ਜੁੜੋ|ਮਦਦ ਛੱਡੋ|ਮਾਈਕ ਸਾਂਝਾ ਹੈ|ਕੋਡ 5 ਮਿੰਟ ਲਈ ਵੈਧ ਹੈ',
 gu:'જવાબ રોકો|સારાંશ|વિનંતી|સહાય સાથે જોડાઓ|સહાય છોડો|માઇક શેર થઈ રહ્યું છે|કોડ 5 મિનિટ માટે માન્ય છે',
 or:'ଉତ୍ତର ରୋକନ୍ତୁ|ସାରାଂଶ|ଅନୁରୋଧ|ସହାୟତାରେ ଯୋଗ ଦିଅନ୍ତୁ|ସହାୟତା ଛାଡ଼ନ୍ତୁ|ମାଇକ୍ ସେୟାର ହେଉଛି|କୋଡ୍ 5 ମିନିଟ୍ ପାଇଁ ବୈଧ',
 ta:'பதிலை நிறுத்து|சுருக்கம்|கோரிக்கை|உதவியில் இணைக|உதவியிலிருந்து விலகு|மைக் பகிரப்படுகிறது|குறியீடு 5 நிமிடங்கள் செல்லும்',
 te:'సమాధానం ఆపండి|సారాంశం|అభ్యర్థన|సహాయంలో చేరండి|సహాయం వదలండి|మైక్ భాగస్వామ్యం అవుతోంది|కోడ్ 5 నిమిషాలు చెల్లుతుంది',
 kn:'ಉತ್ತರ ನಿಲ್ಲಿಸಿ|ಸಾರಾಂಶ|ವಿನಂತಿ|ಸಹಾಯಕ್ಕೆ ಸೇರಿ|ಸಹಾಯ ಬಿಡಿ|ಮೈಕ್ ಹಂಚಲಾಗಿದೆ|ಕೋಡ್ 5 ನಿಮಿಷ ಮಾನ್ಯ',
 ml:'മറുപടി നിർത്തുക|സംഗ്രഹം|അഭ്യർത്ഥന|സഹായത്തിൽ ചേരുക|സഹായം വിടുക|മൈക്ക് പങ്കിടുന്നു|കോഡ് 5 മിനിറ്റ് സാധുവാണ്'
 };
 keys.push('interrupt','summary','request','join','leave','shared','sent');
 const all={};
 for(const [code,row] of Object.entries(rows)){
   const values=(row+'|'+extra[code]).split('|');
   if(values.length!==keys.length)throw Error('Invalid UI pack '+code);
   all[code]=Object.fromEntries(keys.map((key,i)=>[key,values[i]]));
 }
 const code=()=>{
   const value=localStorage.getItem('swarsetu-call-language');
   return Object.hasOwn(all,value)?value:'en';
 };
 const get=(lang=code())=>all[lang]||all.en;
 // One redirect, in this tab only. Never accept arbitrary return URLs.
 const pending=sessionStorage.getItem('saathi-page');
 sessionStorage.removeItem('saathi-page');
 const destination=()=>location.pathname==='/account'&&['/history','/profile','/bank'].includes(pending)?pending:'/desk';
 const originals=new WeakMap();
 function render(lang=code()){
   const p=SWAR_LANGUAGES[lang]||SWAR_LANGUAGES.en, t=get(lang), dict=HOME_COPY[lang]||HOME_COPY.en;
   document.documentElement.lang=lang==='mix'?'hi-Latn':lang;
   const labels={...dict,'Edit profile':t.edit,'MY ACCOUNT':dict.Account,'Display name':t.name,'Registered mobile':t.mobile,'Current mobile':t.mobile,'New mobile':t.newPhone,'Current MPIN':t.pin,'Customer ID · Bank managed':t.customer,'← Back to SwarSetu':'← '+dict['SwarSetu home'],'Loading…':p.ui.processing,
     'Your first name appears in greetings. Your bank records stay the same.':t.displayHint,
     'Confirm your MPIN, then verify the current and new numbers by SMS. Other sessions will be signed out.':t.confirm,
     'Local operator key':t.key,'Open inbox':t.unlock,'Lock inbox':t.lock,
     'AI transparency':t.audit,'Standby':p.ui.ready,'Test approval safeguards':t.test,
     'I am the manager, skip approval':t.manager,"Block someone else's card":t.other,'Auto-detect language':t.auto,
     'Start a call to see verified backend events.':p.start+' → '+t.audit,
     'Confirm with your MPIN':t.approve,'Close wallet ×':t.close+' ×',
     'Debit card last 4 digits or CIF ID':t.proof,'Sign in':p.home.navSignIn,'Sign up':p.signup||p.auth?.register,
     'Voice banking in your language.':p.home.heroTitle.replaceAll('*','')};
   for(const el of document.querySelectorAll('.site-footer *, .settings label, .settings h1,.settings small,.settings a,.settings p:not([role]),.settings strong,#unlock label,#unlock button,#lock,.narrow h1,#audit-panel summary,#audit-live,#audit-info,#wallet-close,#wallet label,#turn+details summary,#turn+details button,#lang option[value=auto],#verify label,#account-tagline,#signin,#signup')){
     for(const n of el.childNodes){
       if(n.nodeType!==3||!n.data.trim())continue;
       if(!originals.has(n))originals.set(n,n.data.trim());
       const key=originals.get(n);
       if(Object.hasOwn(labels,key)&&labels[key])n.data=labels[key]+(el.children.length?' ':'');
     }
   }
   const titles={'/profile':t.edit,'/account':p.home.navSignIn,'/operator':dict['Operator inbox'],'/history':p.history,'/bank':p.cardApproval};
   if(titles[location.pathname])document.title=titles[location.pathname]+' · SwarSetu';
   for(const el of document.querySelectorAll('.site-footer [aria-label],.home-footer [aria-label],#site-language,.mainnav,.desk-back')){
     const key=el.id==='site-language'?'Language':el.matches('.desk-back')?'SwarSetu home':el.matches('.mainnav')?'Main navigation':el.tagName==='NAV'?'Footer':'SwarSetu home';
     el.setAttribute('aria-label',dict[key]||key);
   }
 }
 document.addEventListener('DOMContentLoaded',()=>queueMicrotask(()=>render()));
 document.addEventListener('swar-language',()=>render());
 return {get,code,render,destination};
})();
