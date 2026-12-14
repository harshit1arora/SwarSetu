(() => {
  const el=id=>document.getElementById(id);
  const form=el('settings'), display=el('display'), fields=el('numbers'), change=el('change');
  const save=el('save'), status=el('status');
  let original='', busy=false;
  function notify(text,error=false){
    status.setAttribute('role',error?'alert':'status');
    status.textContent=text;
  }
  function update(){
    el('avatar').textContent=display.value.trim().split(/\s+/).slice(0,2).map(s=>Array.from(s)[0]).join('').toUpperCase()||'S';
    save.disabled=busy||!display.value.trim()||(fields.hidden&&display.value.trim()===original);
    save.textContent=busy?'Saving…':fields.hidden?'Save changes':'Verify both numbers & save';
  }
  function toggle(open){
    fields.hidden=fields.disabled=!open;
    change.setAttribute('aria-expanded',String(open));
    change.textContent=open?'Cancel change':'Change number';
    if(!open) fields.querySelectorAll('input').forEach(i=>i.value='');
    update();
  }
  function showPhone(suffix){
    el('mobile').textContent=suffix?'Verified · +91 •••••• '+suffix:'No verified number';
  }
  change.onclick=()=>{notify('');toggle(fields.hidden);};
  form.oninput=()=>{notify('');update();};
  async function verify(config,phone){
    const {widgetId,tokenAuth}=config;
    let timer;
    try{
      return await Promise.race([smsWidget({widgetId,tokenAuth},phone),
        new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('Verification expired. Please try again.')),180000);})]);
    }finally{clearTimeout(timer);}
  }
  form.onsubmit=async event=>{
    event.preventDefault();
    if(busy||save.disabled)return;
    busy=display.disabled=change.disabled=fields.disabled=true;
    update();
    const displayName=display.value.trim();
    try{
      let result;
      if(fields.hidden){
        result=await accountRequest('profile-save',{displayName});
      }else{
        const normalize=id=>'+91'+el(id).value.replace(/[\s()-]/g,'').replace(/^\+?91(?=\d{10}$)/,'');
        const data={displayName,current:normalize('current'),phone:normalize('next')};
        let config=await accountRequest('profile-phone',{...data,mpin:el('pin').value});
        el('pin').value='';
        for(const phone of [data.current,data.phone]){
          notify('Verify the number ending in '+phone.slice(-4)+' in the SMS window.');
          const accessToken=await verify(config,phone);
          config=await accountRequest('profile-confirm',{...data,challenge:config.challenge,accessToken});
        }
        result=config;
        showPhone(result.suffix);
        toggle(false);
      }
      original=display.value=result.displayName;
      notify('Saved. Your greeting is now “Hi '+original.split(' ')[0]+'”.');
    }catch(e){notify(e.message,true);}
    finally{
      el('pin').value='';
      busy=display.disabled=change.disabled=false;
      fields.disabled=fields.hidden;
      update();
    }
  };
  accountRequest('profile-details').then(data=>{
    original=display.value=data.displayName;
    display.disabled=false;
    showPhone(data.suffix);
    change.hidden=!data.canChange;
    el('customer').value=data.customer;
    update();
  }).catch(e=>notify(e.message,true));
})();
