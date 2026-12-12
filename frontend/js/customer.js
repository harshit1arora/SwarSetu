(() => {
  const $=id=>document.getElementById(id), form=$('account-form'), fields=form.elements;
  const params=new URLSearchParams(location.search);
  let signup, challenge, busy=false;
  function render(){
    const verify=Boolean(challenge), initial=signup&&!verify;
    $('signin').setAttribute('aria-pressed',String(!signup));
    $('signup').setAttribute('aria-pressed',String(signup));
    $('account-title').textContent=signup?'Activate your account':'Welcome back';
    $('hint').textContent=signup?'Registered demo customers only. No SMS will be sent.':'Sign in with your registered mobile and MPIN.';
    $('verify').hidden=$('verify').disabled=!verify;
    fields.phone.readOnly=verify;
    $('pin-label').hidden=fields.mpin.disabled=initial;
    $('pin-label').querySelector('span').textContent=signup?'Set MPIN':'MPIN';
    fields.mpin.autocomplete=signup?'new-password':'current-password';
    $('submit-account').textContent=initial?'Get demo OTP':signup?'Verify and sign up':'Sign in';
  }
  function mode(value){
    if(busy)return;
    signup=value;challenge=null;
    form.reset();$('account-message').textContent=$('demo-code').textContent='';
    render();
  }
  $('signin').onclick=()=>mode(false);
  $('signup').onclick=()=>mode(true);
  $('reset-otp').onclick=()=>{const n=fields.phone.value;mode(true);fields.phone.value=n;};
  mode(params.get('mode')==='signup');
  form.onsubmit=async e=>{
    e.preventDefault();
    if(busy)return;
    busy=$('submit-account').disabled=true;
    $('account-message').textContent='';
    try{
      const action=signup?(challenge?'customer-enroll':'customer-otp'):'customer-login';
      const result=await accountRequest(action,{...Object.fromEntries(new FormData(form)),challenge});
      if(result.challenge){
        challenge=result.challenge;
        $('demo-code').textContent='Simulated OTP · '+result.simulatedOtp+' · expires in 3 minutes';
        render(); fields.otp.focus();
      }else{
        const phone=params.get('phone');
        location.replace(['callback','inbound'].includes(phone)?'/?verifyPhone='+phone:'/desk');
      }
    }catch(err){$('account-message').textContent=err.message;fields.mpin.value='';}
    finally{busy=$('submit-account').disabled=false;}
  };
})();
