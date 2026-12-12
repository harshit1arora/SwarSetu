const accountForm=document.querySelector('#account-form');
let accountMode='signin';
for(const mode of ['signin','signup']){
  document.getElementById(mode).onclick=()=>{
    accountMode=mode;
    document.getElementById('mobile-options').open=false;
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
    location.assign('/desk');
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
      const link=document.createElement('a');
      link.className='link';
      link.href='https://swarsetu-nine.vercel.app/account';
      link.textContent='Use Google on live SwarSetu ↗';
      box.append(link);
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
        location.replace('/desk');
      }catch(e){status.textContent=e.message;}
    }});
    google.accounts.id.renderButton(box,{theme:'outline',size:'large',text:'continue_with',shape:'pill'});
  };
  sdk.onerror=()=>box.textContent='Google sign-in could not load. You can sign in with your sandbox account.';
  document.head.append(sdk);
}
googleSignIn().catch(e=>document.getElementById('account-message').textContent=e.message);
const mobileForm=document.querySelector('#mobile-form');
async function mobileAction(action){
  const status=document.querySelector('#mobile-status');
  try{
    const data=Object.fromEntries(new FormData(mobileForm));
    const res=await fetch('/api/mobile/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(action==='send'?{phone:data.phone}:data)});
    const result=await res.json();
    if(!res.ok)throw Error(result.error || 'Verification failed');
    if(action==='send')status.textContent='Check your registered mobile for the SMS code.';
    else location.assign('/desk');
  }catch(err){status.textContent=err.message;}
}
document.querySelector('#send-otp').onclick=()=>mobileAction('send');
mobileForm.onsubmit=e=>{e.preventDefault();mobileAction(e.submitter.value);};
