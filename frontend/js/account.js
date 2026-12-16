function afterLogin(){
  return SiteUI.destination();
}
const accountForm=document.querySelector('#account-form');
const smsToggle=document.getElementById('sms-toggle');
const smsForm=document.getElementById('sms-login');
const smsText={
  en:['Log in with OTP','Use password','Verified mobile number','Send OTP'],
  hi:['ओटीपी से लॉग इन करें','पासवर्ड इस्तेमाल करें','सत्यापित मोबाइल नंबर','ओटीपी भेजें'],
  mix:['OTP se login karein','Password use karein','Verified mobile number','OTP bhejein'],
  gu:['OTP વડે લૉગ ઇન કરો','પાસવર્ડ વાપરો','ચકાસેલો મોબાઇલ નંબર','OTP મોકલો'],
  mr:['OTP ने लॉग इन करा','पासवर्ड वापरा','पडताळलेला मोबाइल क्रमांक','OTP पाठवा'],
  ta:['OTP மூலம் உள்நுழையவும்','கடவுச்சொல்லைப் பயன்படுத்தவும்','சரிபார்க்கப்பட்ட கைபேசி எண்','OTP அனுப்பவும்'],
  te:['OTPతో లాగిన్ అవ్వండి','పాస్‌వర్డ్ వాడండి','ధృవీకరించిన మొబైల్ నంబర్','OTP పంపండి'],
  kn:['OTP ಮೂಲಕ ಲಾಗಿನ್ ಮಾಡಿ','ಪಾಸ್‌ವರ್ಡ್ ಬಳಸಿ','ಪರಿಶೀಲಿಸಿದ ಮೊಬೈಲ್ ಸಂಖ್ಯೆ','OTP ಕಳುಹಿಸಿ'],
  ml:['OTP വഴി ലോഗിൻ ചെയ്യുക','പാസ്‌വേഡ് ഉപയോഗിക്കുക','സ്ഥിരീകരിച്ച മൊബൈൽ നമ്പർ','OTP അയയ്ക്കുക'],
  bn:['OTP দিয়ে লগ ইন করুন','পাসওয়ার্ড ব্যবহার করুন','যাচাই করা মোবাইল নম্বর','OTP পাঠান'],
  pa:['OTP ਨਾਲ ਲੌਗ ਇਨ ਕਰੋ','ਪਾਸਵਰਡ ਵਰਤੋ','ਤਸਦੀਕ ਕੀਤਾ ਮੋਬਾਈਲ ਨੰਬਰ','OTP ਭੇਜੋ'],
  as:['OTP ৰে লগ ইন কৰক','পাছৱৰ্ড ব্যৱহাৰ কৰক','যাচাই কৰা মোবাইল নম্বৰ','OTP পঠাওক'],
  or:['OTP ଦ୍ୱାରା ଲଗ୍ ଇନ୍ କରନ୍ତୁ','ପାସୱାର୍ଡ ବ୍ୟବହାର କରନ୍ତୁ','ଯାଞ୍ଚ ହୋଇଥିବା ମୋବାଇଲ ନମ୍ବର','OTP ପଠାନ୍ତୁ']
};
let smsEnabled=false, smsVersion=0;
function showSms(active){
  smsVersion++;
  const labels=smsText[localStorage.getItem('swarsetu-call-language')]||smsText.en;
  smsToggle.hidden=!smsEnabled||accountMode!=='signin';
  smsToggle.setAttribute('aria-expanded',String(active));
  smsToggle.querySelector('span').textContent=labels[active?1:0];
  accountForm.hidden=active;
  smsForm.hidden=!active;
  smsForm.querySelector('span').textContent=labels[2];
  smsForm.querySelector('button').textContent=labels[3];
  smsForm.querySelector('button').disabled=false;
  smsForm.querySelector('p').textContent='';
  smsForm.phone.readOnly=false;
  if(active){accountForm.password.value='';smsForm.phone.focus();}
}
async function smsRequest(action,data={}){
  const response=await fetch('/api/mobile/login/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const result=await response.json();
  if(!response.ok)throw Error(result.error||'Please try again.');
  return result;
}
smsToggle.onclick=()=>showSms(smsForm.hidden);
smsRequest('status').then(result=>{smsEnabled=result.enabled;showSms(false);show(currentView);}).catch(()=>{});
smsForm.onsubmit=async event=>{
  event.preventDefault();
  const button=smsForm.querySelector('button'),status=smsForm.querySelector('p');
  const phone=smsForm.phone.value.replace(/[ ()-]/g,'').replace(/^(?:91)?([6-9][0-9]{9})$/,'+91$1');
  const version=++smsVersion;
  button.disabled=smsForm.phone.readOnly=true;
  status.textContent='';
  try{
    const config=await smsRequest('send',{phone});
    if(version!==smsVersion)return;
    const proof=await smsWidget(config,phone);
    if(version!==smsVersion)return;
    await smsRequest('verify',{phone,proof});
    location.replace(afterLogin());
  }catch(error){
    if(version===smsVersion)status.textContent=error.message;
  }finally{
    if(version===smsVersion)button.disabled=smsForm.phone.readOnly=false;
  }
};
let accountMode='signin';
const registerForm=document.getElementById('register-form');
const resetForm=document.getElementById('reset-form');
const forgotLink=document.getElementById('forgot-link');
const mpinForm=document.getElementById('mpin-form');
const mpinLink=document.getElementById('mpin-link');
const googleBox=document.getElementById('google-auth');
let registration={enabled:false,otp:false,widget:false};
function authText(){
  const language=localStorage.getItem('swarsetu-call-language')||'en';
  const pack=SWAR_LANGUAGES[language]||SWAR_LANGUAGES.en;
  if(pack.auth)return {...SWAR_LANGUAGES.en.auth,...pack.auth};
  const t=SiteUI.get(language);
  const [forgot,next,hint,again,characters,invalid,updated,or]={
    mr:'पासवर्ड विसरलात?|पुढे|ग्राहक क्रमांक स्वागत संचात किंवा खाते विवरणात पहा.|पुन्हा|अक्षरे|जुळत नाही|बदलले|किंवा',
    gu:'પાસવર્ડ ભૂલી ગયા?|આગળ|ગ્રાહક નંબર સ્વાગત કિટ કે ખાતાના પત્રકમાં જુઓ.|ફરી|અક્ષરો|મેળ નથી|બદલાયું|અથવા',
    pa:'ਪਾਸਵਰਡ ਭੁੱਲ ਗਏ?|ਅੱਗੇ|ਗਾਹਕ ਨੰਬਰ ਸਵਾਗਤ ਕਿੱਟ ਜਾਂ ਖਾਤੇ ਦੇ ਵੇਰਵੇ ਵਿੱਚ ਵੇਖੋ।|ਦੁਬਾਰਾ|ਅੱਖਰ|ਮੇਲ ਨਹੀਂ ਖਾਂਦਾ|ਬਦਲਿਆ|ਜਾਂ',
    bn:'পাসওয়ার্ড ভুলেছেন?|এগিয়ে যান|স্বাগত কিট বা অ্যাকাউন্ট বিবরণীতে গ্রাহক নম্বর দেখুন।|আবার|অক্ষর|মিলছে না|বদলেছে|অথবা',
    as:'পাছৱৰ্ড পাহৰিলে?|আগবাঢ়ক|স্বাগতম কিট বা একাউণ্টৰ বিৱৰণীত গ্ৰাহক নম্বৰ চাওক।|পুনৰ|আখৰ|মিলা নাই|সলনি হ’ল|অথবা',
    or:'ପାସୱାର୍ଡ ଭୁଲିଗଲେ?|ଆଗକୁ|ସ୍ୱାଗତ କିଟ୍ ବା ଖାତା ବିବରଣୀରେ ଗ୍ରାହକ ନମ୍ବର ଦେଖନ୍ତୁ।|ପୁଣି|ଅକ୍ଷର|ମେଳ ଖାଉନାହିଁ|ବଦଳିଲା|ବା',
    ta:'கடவுச்சொல் மறந்துவிட்டதா?|தொடர்க|வரவேற்புத் தொகுப்பு அல்லது கணக்கு அறிக்கையில் வாடிக்கையாளர் எண்ணைக் காணலாம்.|மீண்டும்|எழுத்துகள்|பொருந்தவில்லை|மாற்றப்பட்டது|அல்லது',
    te:'పాస్‌వర్డ్ మర్చిపోయారా?|కొనసాగండి|స్వాగత కిట్ లేదా ఖాతా వివరాల్లో ఖాతాదారు సంఖ్య చూడండి.|మళ్లీ|అక్షరాలు|సరిపోలలేదు|మారింది|లేదా',
    kn:'ಪಾಸ್‌ವರ್ಡ್ ಮರೆತಿರಾ?|ಮುಂದೆ|ಸ್ವಾಗತ ಕಿಟ್ ಅಥವಾ ಖಾತೆ ವಿವರದಲ್ಲಿ ಗ್ರಾಹಕ ಸಂಖ್ಯೆ ನೋಡಿ.|ಮತ್ತೆ|ಅಕ್ಷರಗಳು|ಹೊಂದುವುದಿಲ್ಲ|ಬದಲಾಗಿದೆ|ಅಥವಾ',
    ml:'പാസ്‌വേഡ് മറന്നോ?|തുടരുക|സ്വാഗത കിറ്റിലോ അക്കൗണ്ട് സ്റ്റേറ്റ്മെന്റിലോ ഉപഭോക്തൃ നമ്പർ കാണാം.|വീണ്ടും|അക്ഷരങ്ങൾ|പൊരുത്തപ്പെടുന്നില്ല|മാറ്റി|അല്ലെങ്കിൽ'
  }[language].split('|');
  const card=t.proof.split(' '+or+' ')[0].split(/ বা | ବା /)[0];
  return {login:pack.signIn,register:pack.signup,submitLogin:pack.signIn,username:pack.username,password:pack.password,
    forgot,back:'← '+pack.signIn,customerId:t.customer,card,customerHint:hint,next,mobile:t.mobile,mobileHint:t.signupHint,sendOtp:t.otp,
    otp:'OTP',verify:pack.otpButton,verified:t.verified,newUsername:pack.username,newPassword:pack.password,confirm:pack.password+' · '+again,
    passwordHint:'10+ '+characters,mismatch:pack.password+' · '+invalid,finish:pack.signup,resetTitle:forgot,resetHint:t.signupHint,
    resetDone:pack.password+' · '+updated,setPassword:pack.password+' · '+t.save,step:'{n} / 3',working:pack.ui.processing,
    customerOrMobile:t.customer+' '+or+' '+t.mobile,mpin:t.set+' (6)',mpinConfirm:'MPIN · '+again,mpinHint:t.approve,
    mpinMismatch:'MPIN · '+invalid,mpinLogin:'MPIN · '+pack.signIn,mpinEnter:'MPIN'};

}
function normalPhone(value){
  return value.replace(/[ ()-]/g,'').replace(/^(?:\+?91)?([6-9][0-9]{9})$/,'+91$1');
}
async function mobileRequest(path,data={}){
  const response=await fetch('/api/mobile/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const result=await response.json().catch(()=>({}));
  if(!response.ok)throw Error(result.error||'Please try again.');
  return result;
}
function status(form,text=''){form.querySelector('p[role=status]').textContent=text;}
async function busy(form,task){
  const buttons=[...form.querySelectorAll('button')];
  buttons.forEach(b=>b.disabled=true);
  status(form,authText().working);
  try{await task();status(form);}
  catch(error){status(form,error.message);}
  finally{buttons.forEach(b=>b.disabled=false);}
}
let currentView='signin';
function show(view){
  // view: signin | signup | register | reset | mpin
  currentView=view;
  accountForm.hidden=!['signin','signup'].includes(view);
  mpinForm.hidden=view!=='mpin';
  mpinLink.hidden=view!=='signin'||!registration.enabled;
  registerForm.hidden=view!=='register';
  resetForm.hidden=view!=='reset';
  // Dataset modes have no Google or free sign-up: every login is a registered customer.
  googleBox.hidden=view!=='signin'||registration.enabled;
  forgotLink.hidden=view!=='signin'||!registration.otp;
  if(view!=='signin')smsForm.hidden=true;
  smsToggle.hidden=view!=='signin'||!smsEnabled;
}
for(const mode of ['signin','signup']){
  document.getElementById(mode).onclick=()=>{
    accountMode=mode;
    showSms(false);
    for(const key of ['signin','signup']) document.getElementById(key).setAttribute('aria-pressed',String(key===mode));
    accountForm.password.autocomplete=mode==='signup'?'new-password':'current-password';
    accountForm.password.value='';
    document.getElementById('account-message').textContent='';
    if(mode==='signup'&&registration.enabled){registerStep(1);show('register');}
    else show(mode);
    accountLabels();
  };
}
accountForm.onsubmit=async event=>{
  event.preventDefault();
  const submit=document.getElementById('submit-account');
  submit.disabled=true;
  try{
    await accountRequest(accountMode,{name:accountForm.username.value,password:accountForm.password.value});
    location.assign(afterLogin());
  } catch(error){document.getElementById('account-message').textContent=error.message;}
  finally{submit.disabled=false;}
};

// Registration: Customer ID + card last 4 -> mobile OTP -> username and password.
let regStep=1,regPhone='';
function registerStep(n){
  regStep=n;
  for(const set of registerForm.querySelectorAll('fieldset'))set.hidden=Number(set.dataset.step)!==n;
  const otp=registerForm.otp.closest('label');
  if(n===2){otp.hidden=true;registerForm.otp.value='';registerForm.phone.readOnly=false;}
  registerForm.querySelector('fieldset[data-step="2"] button').textContent=authText()[n===2&&!otp.hidden?'verify':'sendOtp'];
  status(registerForm);
  accountLabels();
  registerForm.querySelector(`fieldset[data-step="${n}"] input`).focus();
}
async function registerVerified(result){
  registerForm.querySelector('.verified-note').textContent=authText().verified+' '+result.suffix;
  registerStep(3);
}
registerForm.onsubmit=event=>{
  event.preventDefault();
  const f=registerForm,t=authText();
  busy(f,async()=>{
    if(regStep===1){
      // Either a Customer ID or the mobile number on the customer record, plus the card's last 4.
      const entry=f.customer.value.trim(),digits=entry.replace(/[ ()+-]/g,'');
      const byMobile=/^(?:91|0)?[0-9]{10}$/.test(digits);
      await mobileRequest('register/start',byMobile?{phone:entry,card:f.card.value.trim()}:{customer:entry,card:f.card.value.trim()});
      f.card.value='';
      registerStep(2);
      if(byMobile){f.phone.value=normalPhone(entry);f.phone.readOnly=true;}
    }else if(regStep===2){
      const otp=f.otp.closest('label');
      if(otp.hidden){
        regPhone=normalPhone(f.phone.value);
        const config=await mobileRequest('register/send',{phone:regPhone});
        if(config.widgetId){
          const proof=await smsWidget(config,regPhone);
          return registerVerified(await mobileRequest('register/verify',{phone:regPhone,proof}));
        }
        otp.hidden=false;f.phone.readOnly=true;f.otp.focus();
        f.querySelector('fieldset[data-step="2"] button').textContent=t.verify;
      }else{
        await registerVerified(await mobileRequest('register/verify',{phone:regPhone,otp:f.otp.value.trim()}));
      }
    }else{
      if(f.password.value!==f.confirm.value)throw Error(t.mismatch);
      if(f.mpin.value!==f.mpinConfirm.value)throw Error(t.mpinMismatch);
      await mobileRequest('register/finish',{name:f.username.value,password:f.password.value,mpin:f.mpin.value});
      f.password.value=f.confirm.value=f.mpin.value=f.mpinConfirm.value='';
      location.replace(SiteUI.destination());
    }
  });
};

// Forgot password: username + registered mobile -> OTP -> new password.
let resetSent=false;
forgotLink.onclick=()=>{
  resetSent=false;
  resetForm.reset();
  resetForm.otp.closest('label').hidden=true;
  resetForm.password.closest('label').hidden=false;
  resetForm.username.value=accountForm.username.value;
  status(resetForm);
  show('reset');
  accountLabels();
  resetForm.username.focus();
};
resetForm.querySelector('button[type=button]').onclick=()=>document.getElementById('signin').click();
resetForm.onsubmit=event=>{
  event.preventDefault();
  const f=resetForm,t=authText();
  busy(f,async()=>{
    if(f.password.value.length<10)throw Error(t.passwordHint);
    if(!resetSent){
      const config=await mobileRequest('reset/send',{name:f.username.value,phone:normalPhone(f.phone.value)});
      if(config.widgetId){
        const proof=await smsWidget(config,normalPhone(f.phone.value));
        await mobileRequest('reset/verify',{proof,password:f.password.value});
        return resetFinished();
      }
      resetSent=true;
      f.otp.closest('label').hidden=false;f.otp.focus();
      f.querySelector('button[type=submit]').textContent=t.setPassword;
      return;
    }
    await mobileRequest('reset/verify',{otp:f.otp.value.trim(),password:f.password.value});
    resetFinished();
  });
};
function resetFinished(){
  const message=authText().resetDone;
  document.getElementById('signin').click();
  accountForm.username.value=resetForm.username.value;
  resetForm.reset();
  document.getElementById('account-message').textContent=message;
  accountForm.password.focus();
}

function accountLabels(){
  const language = localStorage.getItem('swarsetu-call-language') || 'en';
  const pack = SWAR_LANGUAGES[language] || SWAR_LANGUAGES.en;
  const t = authText();
  document.documentElement.lang = pack.locale || 'en';
  const headlines = {en:'Voice banking in your language.', mix:'Voice banking, aapki bhasha mein.', hi:'अपनी भाषा में वॉइस बैंकिंग।', gu:'તમારી ભાષામાં વૉઇસ બેન્કિંગ.', mr:'तुमच्या भाषेत व्हॉइस बँकिंग.', ta:'உங்கள் மொழியில் குரல் வழி வங்கிச் சேவை.', te:'మీ భాషలో వాయిస్ బ్యాంకింగ్.', kn:'ನಿಮ್ಮ ಭಾಷೆಯಲ್ಲಿ ಧ್ವನಿ ಬ್ಯಾಂಕಿಂಗ್.', ml:'നിങ്ങളുടെ ഭാഷയിൽ വോയ്‌സ് ബാങ്കിങ്.', bn:'আপনার ভাষায় ভয়েস ব্যাংকিং।', pa:'ਤੁਹਾਡੀ ਭਾਸ਼ਾ ਵਿੱਚ ਵੌਇਸ ਬੈਂਕਿੰਗ।', as:'আপোনাৰ ভাষাত ভইচ বেংকিং।', or:'ଆପଣଙ୍କ ଭାଷାରେ ଭଏସ୍ ବ୍ୟାଙ୍କିଙ୍ଗ୍।'};
  document.getElementById('account-tagline').textContent = headlines[language] || headlines.en;
  const register = registration.enabled;
  document.querySelector('#signin').textContent = pack.auth ? t.login : (pack.signIn || t.login);
  document.querySelector('#signup').textContent = register || pack.auth ? t.register : (pack.signup || t.register);
  accountForm.username.parentElement.firstChild.textContent=pack.username || t.username;
  accountForm.password.parentElement.firstChild.textContent=pack.password || t.password;
  const create=accountMode==='signup';
  document.querySelector('#submit-account').textContent=create?(pack.signup || t.register):(pack.auth ? t.submitLogin : (pack.signIn || t.submitLogin));
  document.querySelector('#account-title').textContent=create?t.register:t.login;
  forgotLink.textContent=t.forgot;
  for(const node of document.querySelectorAll('#register-form [data-text],#reset-form [data-text],#mpin-form [data-text],#mpin-link')){
    const key=node.dataset.text;
    if(key==='step')node.textContent=t.step.replace('{n}',regStep);
    else if(!(node.tagName==='BUTTON'&&node.closest('fieldset[data-step="2"]')))node.textContent=t[key]||node.textContent;
  }
  if(resetSent)resetForm.querySelector('button[type=submit]').textContent=t.setPassword;
}
document.addEventListener('swar-language',accountLabels);
accountLabels();
mobileRequest('register/status').then(result=>{
  registration=result;
  accountLabels();
  if(accountMode==='signup'&&registration.enabled){registerStep(1);show('register');}
  else show(accountMode);
}).catch(()=>{});
if (new URLSearchParams(location.search).get('mode') === 'signup') document.getElementById('signup').click();

async function googleSignIn(){
  const box=document.getElementById('google-auth');
  const config=await accountRequest('google-config');
  if(!config.enabled){
    if(['localhost','127.0.0.1'].includes(location.hostname)){
      box.textContent='Local test · Use a personal test username and password. Mobile verification is separate from the live site.';
      return;
    }
    const button=document.createElement('button');
    button.type='button';button.disabled=true;button.className='light';
    button.textContent='Continue with Google';
    const note=document.createElement('small');
    note.textContent='Waiting for the sandbox Google client ID.';
    box.append(button,note);
    return;
  }
  const sdk=document.createElement('script');
  sdk.src='https://accounts.google.com/gsi/client';sdk.async=true;
  sdk.onload=()=>{
    const status=document.getElementById('google-status');
    google.accounts.id.initialize({client_id:config.client,nonce:config.nonce,ux_mode:'popup',use_fedcm_for_button:false,callback:async ({credential})=>{
      status.textContent='Signing in…';
      try{
        const account=await accountRequest('google',{credential});
        const profile=await accountRequest('profile');
        if(!profile.name || profile.name!==account.name)throw Error('Your session could not be saved. Allow cookies for this site and try again.');
        location.replace(afterLogin());
      }catch(e){status.textContent=e.message;}
    }});
    google.accounts.id.renderButton(box,{theme:'outline',size:'large',text:'continue_with',shape:'pill'});
  };
  sdk.onerror=()=>box.textContent='Google sign-in could not load. You can sign in with your sandbox account.';
  document.head.append(sdk);
}
googleSignIn().catch(e=>document.getElementById('account-message').textContent=e.message);

// Mobile + MPIN login for registered customers.
mpinLink.onclick=()=>{show('mpin');status(mpinForm);mpinForm.phone.focus();};
mpinForm.querySelector('button.link').onclick=()=>show('signin');
mpinForm.onsubmit=event=>{
  event.preventDefault();
  busy(mpinForm,async()=>{
    const mpin=mpinForm.mpin.value;mpinForm.mpin.value='';
    await mobileRequest('mpin/login',{phone:normalPhone(mpinForm.phone.value),mpin});
    location.assign(SiteUI.destination());
  });
};
