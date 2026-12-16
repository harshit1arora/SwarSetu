async function accountRequest(action, data={}) {
  const response=await fetch('/api/account/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const result=await response.json();
  if(!response.ok)throw Error(result.error || 'Please try again.');
  return result;
}
(()=>{
  const nav=document.querySelector('#site-nav');
  if (!nav) {
    document.documentElement.dataset.theme = localStorage.getItem('swarsetu-theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
    initPageLanguage();
    // Deferred page scripts also need the current locale during parsing.
    function initPageLanguage(){
      const picker=document.querySelector('#site-language');
      if(!picker||picker.options.length)return;
      for(const [code,pack] of Object.entries(SWAR_LANGUAGES))picker.add(new Option(pack.name,code));
      picker.value=localStorage.getItem('swarsetu-call-language')||'mix';
      picker.addEventListener('change',()=>{
        localStorage.setItem('swarsetu-call-language',picker.value);
        document.dispatchEvent(new Event('swar-language'));
      });
    }
    window.initPageLanguage=initPageLanguage;
    return;
  }
  let previousY=Math.max(0,window.scrollY);
  window.addEventListener('scroll',()=>{
    const y=Math.max(0,Math.min(window.scrollY,document.documentElement.scrollHeight-window.innerHeight));
    if(y>8&&Math.abs(y-previousY)<5)return;
    nav.classList.toggle('scroll-away',y>8&&y>previousY);
    previousY=y;
  },{passive:true});
  nav.innerHTML='<nav class="mainnav" aria-label="Main navigation"><a class="wordmark" href="/"><img class="brand-glyph" src="/swarsetu.svg" alt="" width="40" height="40"><span class="brand-lockup">SwarSetu<small class="bank-credit"><img src="/au-bank.png" alt="" width="20" height="20">Powered by AU Bank</small></span></a><a href="/desk">Call desk</a><details><summary>Card services</summary><div class="drop"><a href="/desk">Report a lost card</a><a href="/bank" target="_blank" rel="noopener">Approve a card block ↗</a></div></details><div class="nav-preferences"><button id="theme" type="button"></button></div><a class="account-link" href="/account">Login</a></nav>';
  if (document.body.classList.contains('landing')) {
    const menu = nav.querySelector('.mainnav details');
    menu.querySelector('summary').textContent = 'Explore';
    menu.querySelector('.drop').innerHTML = '<a href="#how">How it works</a><a href="#products">Banking products</a><a href="#calculator">EMI calculator</a><a href="#resources">Support</a>';
  }
  {
    const login = nav.querySelector('.account-link');
    const actions = document.createElement('div');
    actions.className = 'nav-account-actions';
    login.before(actions);
    const signup = document.createElement('a');
    signup.className = 'signup-link';
    signup.href = '/account?mode=signup';
    signup.textContent = 'Sign up';
    actions.append(login, signup);
    document.addEventListener('swar-language', event => {
      signup.textContent = event.detail.signup || event.detail.auth?.register || 'Sign up';
    });
  }
  const picker=document.createElement('select');
  picker.id='site-language';picker.setAttribute('aria-label','Language');
  for(const [code,pack] of Object.entries(SWAR_LANGUAGES))picker.add(new Option(pack.name,code));
  nav.querySelector('#theme').before(picker);
  picker.value=localStorage.getItem('swarsetu-call-language') || 'mix';
  picker.onchange=()=>{
    localStorage.setItem('swarsetu-call-language',picker.value);
    const callLanguage=document.querySelector('#lang');
    if(callLanguage && callLanguage.value!==picker.value){
      callLanguage.value=picker.value;callLanguage.dispatchEvent(new Event('change'));
    }
    applyLabels();
  };
  const landing=document.body.classList.contains('explore');
  const translate=key=>window.HOME_COPY?(HOME_COPY[picker.value]?.[key]||key):key;
  const original=new WeakMap();
  function applyLabels(){
    const pack=SWAR_LANGUAGES[picker.value] || {};
    if(pack.locale)document.documentElement.lang=picker.value==='mix'?'hi-Latn':picker.value;
    const targets=[
      ['.history-heading','history'],['.mainnav>a:nth-child(2)','desk'],['body:not(.landing) .mainnav summary','services'],
      ['a.account-link','signIn'],['.grid .bar h2','conversation'],['aside h2','cardApproval'],
      ['.audio-tools summary','audioTools'],['#sample','sampleLabel'],['#testmic','testLabel'],
      ['#footer-desk','desk'],['#footer-approval','cardApproval'],['#footer-history','history'],
      ['#signin','signIn'],['#signup','signup'],
      ['body:has(#start) .intro h1','desk'],['body:has(#wallet) .intro h1','cardApproval']
    ];
    for(const [selector,key] of landing?[]:targets){
      const node=document.querySelector(selector);if(!node)continue;
      if(!original.has(node))original.set(node,node.textContent);
      node.textContent=pack[key] || original.get(node);
    }
    if(landing)syncThemeLabel();
    document.dispatchEvent(new CustomEvent('swar-language',{detail:pack}));
  }
  applyLabels();
  document.addEventListener('DOMContentLoaded',()=>queueMicrotask(applyLabels));
  document.addEventListener('change',event=>{if(event.target.id==='lang'){picker.value=event.target.value;applyLabels();}},true);
  const theme=document.querySelector('#theme');
  const scheme=matchMedia('(prefers-color-scheme: dark)');
  function syncThemeLabel(){
    const dark=document.documentElement.dataset.theme==='dark';
    const control=nav.querySelector('#theme');
    control.textContent=dark?'☀':'☾';
    control.title=translate(dark?'Light mode':'Dark mode');
    control.setAttribute('aria-label',control.title);
  }
  function sync(){
    const mode=localStorage.getItem('swarsetu-theme') || (scheme.matches?'dark':'light');
    document.documentElement.dataset.theme=mode;
    syncThemeLabel();
  }
  theme.onclick=()=>{localStorage.setItem('swarsetu-theme',document.documentElement.dataset.theme==='dark'?'light':'dark');sync();};
  sync();window.addEventListener('storage',sync);scheme.addEventListener('change',sync);
  const menu=nav.querySelector('details');
  document.addEventListener('click',e=>{if(!menu.contains(e.target))menu.open=false;});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&menu.open){menu.open=false;menu.querySelector('summary').focus();}});
  accountRequest('profile').then(({name,displayName})=>{
    if(!name)return;
    const profile=document.createElement('details');
    profile.className='profile-menu';
    profile.innerHTML='<summary aria-label="Profile menu" title="Profile menu"><svg aria-hidden="true" width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><circle cx="12" cy="8" r="3.5"/><path d="M4.5 21v-2a7.5 7.5 0 0 1 15 0v2"/></svg></summary><div class="profile-options"><b></b><a href="/desk">Call desk</a><a href="/history">Chat history</a><a href="/profile">Edit profile</a><button type="button">Sign out</button><small role="status"></small></div>';

    profile.querySelector('button').onclick=async event=>{
      const button=event.currentTarget;
      button.disabled=true;
      try{await accountRequest('logout');location.replace('/account');}
      catch{profile.querySelector('[role=status]').textContent=translate('Could not sign out. Please try again.');button.disabled=false;}
    };
    const labels=()=>{
      const pack=SWAR_LANGUAGES[picker.value]||SWAR_LANGUAGES.en;
      profile.querySelector('b').textContent=SiteUI.get(picker.value).hello+(displayName?' '+displayName.split(' ')[0]:'');
      profile.querySelector('summary').setAttribute('aria-label',translate('Profile menu'));
      profile.querySelector('summary').title=translate('Profile menu');
      profile.querySelector('button').textContent=pack.home.navSignOut||translate('Sign out');
      const links=profile.querySelectorAll('a');links[2].textContent=SiteUI.get(picker.value).edit;
      links[0].textContent=landing?translate('Call desk'):pack.desk||'Call desk';links[1].textContent=landing?translate('Chat history'):pack.history||'Chat history';
    };
    labels();document.addEventListener('swar-language',labels);
    document.addEventListener('click',e=>{if(!profile.contains(e.target))profile.open=false;});
    document.addEventListener('keydown',e=>{if(e.key==='Escape'&&profile.open){profile.open=false;profile.querySelector('summary').focus();}});
    nav.querySelector('.signup-link')?.remove();
    nav.querySelector('.account-link').replaceWith(profile);
    installPhoneVerification(profile).catch(()=>{});
  }).catch(()=>{});
})();

// One shared footer for the call desk, wallet and account pages.
document.addEventListener('DOMContentLoaded', () => {
  if (document.body.classList.contains('auth-page')) return;
  const footer = document.createElement('footer');
  footer.className = 'site-footer';
  footer.innerHTML = `
    <div class="footer-shell">
      <div class="footer-identity"><a href="/" aria-label="SwarSetu home"><img src="/swarsetu.svg" alt="" width="52" height="52"><strong>SwarSetu</strong></a><p class="bank-credit"><img src="/au-bank.png" alt="" width="20" height="20">Powered by AU Bank</p></div>
      <nav class="footer-directory" aria-label="Footer">
        <div><h2>Voice desk</h2><a id="footer-desk" href="/desk">Call desk</a><a id="footer-history" href="/history">Chat history</a></div>
        <div><h2>Card services</h2><a id="footer-approval" href="/bank">Card approval</a><a href="/operator">Operator inbox</a></div>
        <div><h2>Account</h2><a href="/account">Account access</a><a href="/#site-language">Language settings</a></div>
        <div><h2>Resources</h2><a href="https://www.au.bank.in/">AU Bank website ↗</a><a href="https://github.com/harshit1arora/AUreka-2026---AU-Bank">Project repository ↗</a></div>
      </nav>

      <div class="footer-credit"><span>Multilingual financial assistant</span><a href="#">Back to top ↑</a></div>
    </div>`;
  document.body.append(footer);
  SiteUI.render();
});

// A static audio ribbon scales with its panel and respects reduced-motion preferences.
document.addEventListener('DOMContentLoaded', () => {
  for (const canvas of document.querySelectorAll('.voice-field')) {
    const ctx = canvas.getContext('2d');
    if (!ctx) continue;
    const draw = () => {
      const {width, height} = canvas.getBoundingClientRect();
      if (!width || !height) return;
      const scale = Math.min(devicePixelRatio || 1, 2);
      canvas.width = Math.round(width * scale);
      canvas.height = Math.round(height * scale);
      ctx.setTransform(scale, 0, 0, scale, 0, 0);
      const ink = ctx.createLinearGradient(0, 0, width, height * .4);
      for (const [stop, color] of [[0,'#58b9c3'],[.38,'#82ebcf'],[.62,'#d3ffd8'],[.8,'#fab98a'],[1,'#ffc6a0']]) {
        ink.addColorStop(stop,color);
      }
      ctx.strokeStyle = ink;
      for (let strand = 0; strand < 65; strand++) {
        const t = strand / 64;
        ctx.beginPath();
        ctx.globalAlpha = .28 + .5 * Math.sin(Math.PI * t);
        for (let x = -2; x <= width + 3; x += 3) {
          const u = x / width;
          const y = height * (.5 + .21 * Math.sin(u * 6.8 - .8 + t * 2.1)
            + .11 * Math.sin(u * 10.6 + t * 3.1) + (t - .5) * .29);
          if (x === -2) ctx.moveTo(x,y);
          else ctx.lineTo(x,y);
        }
        ctx.stroke();
      }
    };
    draw();
    new ResizeObserver(draw).observe(canvas);
  }
});

function smsWidget(config,number){
  return new Promise((resolve,reject)=>{
      const fail=()=>reject(Error('SMS verification did not finish. Please retry.'));
      const start=()=>window.initSendOTP({...config,identifier:number.slice(1),exposeMethods:false,
        success:data=>resolve(data.message),failure:fail});
      if(window.initSendOTP)return start();
      const sdk=document.createElement('script');
      sdk.src='https://verify.msg91.com/otp-provider.js';
      sdk.onload=()=>{try{start();}catch{fail();}};
      sdk.onerror=fail;
      document.head.append(sdk);
    });
  }

async function installPhoneVerification(profile) {
  async function api(action, data={}) {
    const response=await fetch('/api/mobile/profile/'+action,{
      method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)
    });
    const result=await response.json();
    if(!response.ok)throw Error(result.error || 'Verification unavailable.');
    return result;
  }
  const state=await api('status');
  if(!state.enabled)return;
  const trigger=document.createElement('button');
  trigger.type='button';
  const label=suffix=>{
    const code=SiteUI.code(),t=SiteUI.get(code);
    trigger.textContent=suffix?(state.bound?t.verified:SWAR_LANGUAGES[code].otpButton)+' •••• '+suffix:SWAR_LANGUAGES[code].otpButton;
  };
  label(state.suffix);

  profile.querySelector('.profile-options small').before(trigger);
  const dialog=document.createElement('dialog');
  dialog.className='phone-check';
  dialog.setAttribute('aria-labelledby','profile-phone-title');
  dialog.innerHTML=`<form>
    <h2 id="profile-phone-title">Verify mobile</h2>
    <p>MSG91 sends a temporary SMS code. Your profile saves a protected mobile number fingerprint, the last four digits and verification time. Your login stays the same.</p>
    <label>Indian mobile number<input name="phone" type="tel" autocomplete="tel" value="+91" required pattern="[+]91[6-9][0-9]{9}"></label>
    <label hidden>Six-digit code<input name="otp" autocomplete="one-time-code" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" required disabled></label>
    <div role="status"></div>
    <button type="submit">Send code</button>
    <button type="button" hidden>Change number or resend</button>
    <button type="button">Close</button></form>`;
  document.body.append(dialog);
  const form=dialog.querySelector('form');
  const {phone,otp}=form.elements;
  const localizePhone=()=>{
    const code=SiteUI.code(),t=SiteUI.get(code),pack=SWAR_LANGUAGES[code];
    label(state.suffix);
    dialog.querySelector('h2').textContent=pack.otpButton;
    phone.parentElement.firstChild.textContent='+91 · '+t.mobile;
    otp.parentElement.firstChild.textContent='OTP (6)';
    const buttons=form.querySelectorAll('button');
    buttons[0].textContent=otp.disabled?t.otp:pack.otpButton;
    buttons[1].textContent=t.change+' / '+t.otp;
    buttons[2].textContent=t.close;
  };
  localizePhone();
  document.addEventListener('swar-language',localizePhone);
  const [submit,reset,close]=form.querySelectorAll('button');
  const status=form.querySelector('[role=status]');
  function step(sent){
    phone.readOnly=sent;
    otp.disabled=otp.parentElement.hidden=reset.hidden=!sent;
    otp.value='';
    submit.textContent=sent?SWAR_LANGUAGES[SiteUI.code()].otpButton:SiteUI.get().otp;
    status.textContent=sent?SiteUI.get().sent:'';
    (sent?otp:phone).focus();
  }
  trigger.onclick=()=>{profile.open=false;form.reset();dialog.showModal();step(false);};
  reset.onclick=()=>step(false);
  close.onclick=()=>dialog.close();
  dialog.onclose=()=>form.reset();
  form.onsubmit=async event=>{
    event.preventDefault();
    const sending=otp.disabled;
    submit.disabled=reset.disabled=true;
    phone.readOnly=true;
    try{
      const result=await api(sending?'send':'verify',{phone:phone.value,otp:otp.value});
      if(state.widget){
        const number=phone.value;
        dialog.close();
        profile.querySelector('[role=status]').textContent='';
        const proof=await smsWidget(result,number);
        const verified=await api('verify',{phone:number,proof});
        label(verified.suffix);
        profile.open=true;
        trigger.focus();
      }else if(sending)step(true);
      else {state.suffix=result.suffix;state.bound=true;label(result.suffix);dialog.close();profile.open=true;trigger.focus();}
    }catch(error){
      if(!dialog.open){profile.open=true;profile.querySelector('[role=status]').textContent=error.message;}
      else status.textContent=error.message;
      phone.readOnly=!sending;
    }
    finally{submit.disabled=reset.disabled=false;}
  };
}
