(() => {
  const $=id=>document.getElementById(id), form=$('account-form'), fields=form.elements;
  const params=new URLSearchParams(location.search);
  const message=$('account-message'), googleStatus=$('google-status');
  let signup=false, sms=false, firstLink=false, busy=false, linkTicket;
  function render(){
    const pin=signup||!sms||firstLink;
    $('signin').setAttribute('aria-pressed',String(!signup));
    $('signup').setAttribute('aria-pressed',String(signup));
    $('account-title').textContent=signup?'Activate your account':'Welcome back';
    $('hint').textContent=signup?'Use your registered number. Verify by SMS to finish.':
      firstLink?'Enter your existing MPIN once to connect this phone.':sms?'We’ll send an OTP to your registered mobile.':'Use your registered mobile and MPIN.';
    $('verify').hidden=$('verify').disabled=!signup;
    $('pin-label').hidden=fields.mpin.disabled=!pin;
    $('pin-label').querySelector('span').textContent=signup?'Set MPIN':'MPIN';
    fields.mpin.autocomplete=signup?'new-password':'current-password';
    $('submit-account').textContent=signup?'Verify by SMS and sign up':sms?'Send OTP':'Sign in';
    $('use-otp').hidden=signup||Boolean(linkTicket);
    $('use-otp').textContent=sms?'Use MPIN instead':'Forgot MPIN? Log in with OTP';
  }
  function mode(create,otp=false){
    if(busy)return;
    signup=create;sms=otp||Boolean(linkTicket);firstLink=false;
    fields.mpin.value=fields.proof.value=message.textContent='';
    render();
  }
  $('signin').onclick=()=>mode(false);
  $('signup').onclick=()=>mode(true);
  $('use-otp').onclick=()=>mode(false,!sms);
  mode(params.get('mode')==='signup',params.get('mode')==='otp');
  function enter(){
    const phone=params.get('phone');
    location.replace(['callback','inbound'].includes(phone)?'/?verifyPhone='+phone:'/desk');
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
        const {challenge,widgetId,tokenAuth,needMpin}=await accountRequest('customer-otp',{phone,signup,mpin:!signup?data.mpin:undefined});
        if(needMpin){firstLink=true;render();message.textContent='First-time verification needs your existing MPIN before SMS can be sent.';fields.mpin.focus();return;}
        message.textContent='Complete SMS verification in the MSG91 window.';
        let timer;
        try{
          data.accessToken=await Promise.race([smsWidget({widgetId,tokenAuth},phone),
            new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('Request a new SMS code.')),180000);})]);
        } finally {clearTimeout(timer);}
        data.challenge=challenge;
        if(signup)data.proof=fields.proof.value.trim();
      }
      message.textContent='Signing in…';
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
            if(!signup){sms=true;firstLink=false;render();}
            $('use-otp').hidden=true;
          }catch(err){googleStatus.textContent=err.message;}
          finally{lock(false);}
        }});
      google.accounts.id.renderButton($('google-auth'),{theme:'outline',size:'large',text:'continue_with',shape:'pill'});
    };
    document.head.append(script);
  }
  googleLogin().catch(err=>googleStatus.textContent=err.message);
})();
