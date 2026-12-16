(() => {
  const $=id=>document.getElementById(id), form=$('account-form'), fields=form.elements;
  const params=new URLSearchParams(location.search);
  const message=$('account-message'), googleStatus=$('google-status');
  let signup=false, sms=false, busy=false, linkTicket;
  const t=SiteUI.get(), pack=SWAR_LANGUAGES[SiteUI.code()];
  function render(){
    const pin=signup||!sms;
    $('signin').setAttribute('aria-pressed',String(!signup));
    $('signup').setAttribute('aria-pressed',String(signup));
    $('account-title').textContent=signup?t.activate:t.welcome;
    $('hint').textContent=signup?t.signupHint:sms?t.smsHint:t.authHint;
    fields.phone.parentElement.firstChild.textContent=sms&&!signup?'+91 · '+pack.otpButton:t.mobile;
    $('verify').hidden=$('verify').disabled=!signup;
    $('pin-label').hidden=fields.mpin.disabled=!pin;
    $('pin-label').querySelector('span').textContent=signup?t.set:'MPIN';
    fields.mpin.autocomplete=signup?'new-password':'current-password';
    $('submit-account').textContent=signup?t.activate:sms?t.otp:pack.home.navSignIn;
    $('use-otp').hidden=signup||Boolean(linkTicket);
    $('use-otp').textContent=sms?t.use:pack.home.navSignIn+' · OTP';
  }
  function mode(create,otp=false){
    if(busy)return;
    signup=create;sms=otp||Boolean(linkTicket);
    fields.mpin.value=fields.proof.value=message.textContent='';
    render();
  }
  $('signin').onclick=()=>mode(false);
  $('signup').onclick=()=>mode(true);
  $('use-otp').onclick=()=>mode(false,!sms);
  mode(params.get('mode')==='signup',params.get('mode')==='otp');
  function enter(){
    location.replace(SiteUI.destination());
  }
  function lock(value){
    busy=value;
    for(const id of ['signin','signup','use-otp','submit-account'])$(id).disabled=value;
    fields.phone.readOnly=fields.mpin.readOnly=fields.proof.readOnly=value;
  }
  form.onsubmit=async e=>{
    e.preventDefault();
    if(busy)return;
    const phone=fields.phone.value.replace(/[ ()-]/g,'').replace(/^(?:91)?([0-9]{10})$/,'+91$1');
    if(!/^\+91[6-9][0-9]{9}$/.test(phone)){
      message.textContent='Enter a 10-digit Indian mobile number, with or without +91.';
      fields.phone.focus();return;
    }
    const data={phone,mpin:fields.mpin.value,linkTicket};
    lock(true);message.textContent='';
    try{
      if(signup||sms){
        const {challenge,widgetId,tokenAuth}=await accountRequest('customer-otp',{phone,signup});
        message.textContent='MSG91 · '+pack.otpButton;
        let timer;
        try{
          data.accessToken=await Promise.race([smsWidget({widgetId,tokenAuth},phone),
            new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('Request a new SMS code.')),180000);})]);
        } finally {clearTimeout(timer);}
        data.challenge=challenge;
        if(signup)data.proof=fields.proof.value.trim();
      }
      message.textContent=pack.ui.processing;
      await accountRequest(signup?'customer-enroll':sms?'customer-sms':'customer-login',data);
      enter();
    }catch(err){message.textContent=err.message;fields.mpin.value='';}
    finally{lock(false);}
  };
  async function googleLogin(){
    const cfg=await accountRequest('google-config');
    if(!cfg.enabled)return;
    const script=document.createElement('script');
    script.src='https://accounts.google.com/gsi/client';script.async=true;
    script.onerror=()=>googleStatus.textContent='Google could not load. Try SMS sign-in.';
    script.onload=()=>{
      google.accounts.id.initialize({client_id:cfg.client,nonce:cfg.nonce,ux_mode:'popup',use_fedcm_for_button:false,
        callback:async ({credential})=>{
          if(busy)return;
          lock(true);
          try{
            const result=await accountRequest('google',{credential});
            if(result.name){enter();return;}
            linkTicket=result.linkTicket;
            $('google-auth').hidden=true;
            googleStatus.textContent='Google verified. Complete SMS verification once to link this Google account. Reload to cancel.';
            if(!signup){sms=true;render();}
            $('use-otp').hidden=true;
          }catch(err){googleStatus.textContent=err.message;}
          finally{lock(false);}
        }});
      google.accounts.id.renderButton($('google-auth'),{locale:pack.locale,theme:'outline',size:'large',text:'continue_with',shape:'pill'});
    };
    document.head.append(script);
  }
  googleLogin().catch(err=>googleStatus.textContent=err.message);
})();
