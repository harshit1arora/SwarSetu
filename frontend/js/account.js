function afterLogin(){
  const mode=new URLSearchParams(location.search).get('phone');
  return ['inbound','callback'].includes(mode)?'/?verifyPhone='+mode:'/desk';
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
smsRequest('status').then(result=>{smsEnabled=result.enabled;showSms(false);}).catch(()=>{});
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
for(const mode of ['signin','signup']){
  document.getElementById(mode).onclick=()=>{
    accountMode=mode;
    showSms(false);
    for(const key of ['signin','signup']) document.getElementById(key).setAttribute('aria-pressed',String(key===mode));
    const create=mode==='signup';
    document.getElementById('account-title').textContent=create?'Create your account':'Welcome back';
    accountForm.password.autocomplete=create?'new-password':'current-password';
    accountForm.password.value='';
    document.getElementById('submit-account').textContent=create?'Create account':'Sign in';
    document.getElementById('account-message').textContent='';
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

function accountLabels(){
  const language = localStorage.getItem('swarsetu-call-language') || 'en';
  const pack = SWAR_LANGUAGES[language] || SWAR_LANGUAGES.en;
  document.documentElement.lang = pack.locale || 'en';
  document.querySelector('#signin').textContent = pack.signIn || 'Sign in';
  document.querySelector('#signup').textContent = pack.signup || 'Sign up';
  const headlines = {en:'Voice banking in your language.', mix:'Voice banking, aapki bhasha mein.', hi:'अपनी भाषा में वॉइस बैंकिंग।', gu:'તમારી ભાષામાં વૉઇસ બેન્કિંગ.', mr:'तुमच्या भाषेत व्हॉइस बँकिंग.', ta:'உங்கள் மொழியில் குரல் வழி வங்கிச் சேவை.', te:'మీ భాషలో వాయిస్ బ్యాంకింగ్.', kn:'ನಿಮ್ಮ ಭಾಷೆಯಲ್ಲಿ ಧ್ವನಿ ಬ್ಯಾಂಕಿಂಗ್.', ml:'നിങ്ങളുടെ ഭാഷയിൽ വോയ്‌സ് ബാങ്കിങ്.', bn:'আপনার ভাষায় ভয়েস ব্যাংকিং।', pa:'ਤੁਹਾਡੀ ਭਾਸ਼ਾ ਵਿੱਚ ਵੌਇਸ ਬੈਂਕਿੰਗ।', as:'আপোনাৰ ভাষাত ভইচ বেংকিং।', or:'ଆପଣଙ୍କ ଭାଷାରେ ଭଏସ୍ ବ୍ୟାଙ୍କିଙ୍ଗ୍।'};
  document.getElementById('account-tagline').textContent = headlines[language] || headlines.en;
  accountForm.username.parentElement.firstChild.textContent=pack.username || 'Username';
  accountForm.password.parentElement.firstChild.textContent=pack.password || 'Password';
  const create=accountMode==='signup';
  document.querySelector('#submit-account').textContent=create?(pack.signup || 'Create account'):(pack.signIn || 'Sign in');
  document.querySelector('#account-title').textContent=create?(pack.signup || 'Create your account'):(pack.signIn || 'Welcome back');
}
document.addEventListener('swar-language',accountLabels);
accountLabels();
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
