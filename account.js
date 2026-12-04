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
  };
}
accountForm.onsubmit=async event=>{
  event.preventDefault();
  const submit=document.getElementById('submit-account');
  submit.disabled=true;
  try{
    await accountRequest(accountMode,{name:accountForm.username.value,password:accountForm.password.value});
    location.assign('/');
  } catch(error){document.getElementById('account-message').textContent=error.message;}
  finally{submit.disabled=false;}
};
