const accountForm=document.querySelector('#account-form');
let accountMode='signin';
for(const mode of ['signin','signup']){
  document.getElementById(mode).onclick=()=>{
    accountMode=mode;
    for(const key of ['signin','signup']) document.getElementById(key).setAttribute('aria-pressed',String(key===mode));
    const create=mode==='signup';
    document.getElementById('account-title').textContent=create?'Create your account':'Welcome back';
    document.getElementById('account-help').textContent=create?'Choose a sandbox username and a password of at least 10 characters.':'Sign in to your local sandbox account.';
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
  submit.disabled=true;submit.setAttribute('aria-busy','true');
  try{
    await accountRequest(accountMode,{name:accountForm.username.value,password:accountForm.password.value});
    await lockOpens();
    location.assign('/desk');
  } catch(error){document.getElementById('account-message').textContent=error.message;lockShakes();}
  finally{submit.disabled=false;submit.removeAttribute('aria-busy');}
};
// The padlock scene (account-ui.js) opens before redirects and shakes on errors; capped so sign-in never waits long.
function lockOpens(){
  const lock=window.SwarLock;
  return Promise.race([Promise.resolve(lock&&lock.unlock()),new Promise(done=>setTimeout(done,1200))]).catch(()=>{});
}
function lockShakes(){if(window.SwarLock)window.SwarLock.shake();}

function accountLabels(){
  const pack=SWAR_LANGUAGES[document.querySelector('#site-language').value] || SWAR_LANGUAGES.en;
  accountForm.username.parentElement.firstChild.textContent=pack.username || 'Sandbox username';
  accountForm.password.parentElement.firstChild.textContent=pack.password || 'Password';
  const create=accountMode==='signup';
  document.querySelector('#submit-account').textContent=create?(pack.signup || 'Create account'):(pack.signIn || 'Sign in');
  document.querySelector('#account-title').textContent=create?(pack.signup || 'Create your account'):(pack.signIn || 'Welcome back');
}
document.addEventListener('swar-language',accountLabels);
accountLabels();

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
        await lockOpens();
        location.replace('/desk');
      }catch(e){status.textContent=e.message;lockShakes();}
    }});
    google.accounts.id.renderButton(box,{theme:'outline',size:'large',text:'continue_with',shape:'pill'});
  };
  sdk.onerror=()=>box.textContent='Google sign-in could not load. You can sign in with your sandbox account.';
  document.head.append(sdk);
}
googleSignIn().catch(e=>document.getElementById('account-message').textContent=e.message);
const mobileForm=document.querySelector('#mobile-form');
async function mobileAction(action,button){
  const status=document.querySelector('#mobile-status');
  if(button)button.setAttribute('aria-busy','true');
  try{
    const data=Object.fromEntries(new FormData(mobileForm));
    const res=await fetch('/api/mobile/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(action==='send'?{phone:data.phone}:data)});
    const result=await res.json();
    if(!res.ok)throw Error(result.error || 'Verification failed');
    if(action==='send')status.textContent='Check your registered mobile for the SMS code.';
    else{await lockOpens();location.assign('/desk');}
  }catch(err){status.textContent=err.message;lockShakes();}
  finally{if(button)button.removeAttribute('aria-busy');}
}
document.querySelector('#send-otp').onclick=e=>mobileAction('send',e.currentTarget);
mobileForm.onsubmit=e=>{e.preventDefault();mobileAction(e.submitter.value,e.submitter);};
