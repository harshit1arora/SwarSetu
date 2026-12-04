async function accountRequest(action, data={}) {
  const response=await fetch('/api/account/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  const result=await response.json();
  if(!response.ok)throw Error(result.error || 'Please try again.');
  return result;
}
(()=>{
  const nav=document.querySelector('#site-nav');
  nav.innerHTML='<div class="utility"><div><a href="/">Personal banking</a><span>Local sandbox</span><button id="theme" type="button"></button></div></div><nav class="mainnav" aria-label="Main navigation"><a class="wordmark" href="/"><span class="mark" aria-hidden="true"><i></i><i></i><i></i><i></i></span>SwarSetu</a><a href="/">Call desk</a><details><summary>Card services</summary><div class="drop"><a href="/">Report a lost card</a><a href="/bank" target="_blank" rel="noopener">Approve a card block ↗</a></div></details><a class="account-link" href="/account">Login</a></nav>';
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
  const original=new WeakMap();
  function applyLabels(){
    const pack=SWAR_LANGUAGES[picker.value] || {};
    const targets=[
      ['.history-heading','history'],['.mainnav>a:nth-child(2)','desk'],['.mainnav summary','services'],
      ['a.account-link','signIn'],['.grid .bar h2','conversation'],['aside h2','cardApproval'],
      ['.audio-tools summary','audioTools'],['#sample','sampleLabel'],['#testmic','testLabel'],
      ['.footer-inner nav a:nth-child(1)','desk'],['.footer-inner nav a:nth-child(2)','cardApproval'],
      ['#signin','signIn'],['#signup','signup'],
      ['body:has(#start) .intro h1','desk'],['body:has(#wallet) .intro h1','cardApproval']
    ];
    for(const [selector,key] of targets){
      const node=document.querySelector(selector);if(!node)continue;
      if(!original.has(node))original.set(node,node.textContent);
      node.textContent=pack[key] || original.get(node);
    }
    document.dispatchEvent(new CustomEvent('swar-language',{detail:pack}));
  }
  applyLabels();
  document.addEventListener('DOMContentLoaded',()=>queueMicrotask(applyLabels));
  document.addEventListener('change',event=>{if(event.target.id==='lang'){picker.value=event.target.value;applyLabels();}},true);
  const theme=document.querySelector('#theme');
  const scheme=matchMedia('(prefers-color-scheme: dark)');
  function sync(){
    const mode=localStorage.getItem('swarsetu-theme') || (scheme.matches?'dark':'light');
    document.documentElement.dataset.theme=mode;
    theme.textContent=mode==='dark'?'☀ Light mode':'☾ Dark mode';
  }
  theme.onclick=()=>{localStorage.setItem('swarsetu-theme',document.documentElement.dataset.theme==='dark'?'light':'dark');sync();};
  sync();window.addEventListener('storage',sync);scheme.addEventListener('change',sync);
  const menu=nav.querySelector('details');
  document.addEventListener('click',e=>{if(!menu.contains(e.target))menu.open=false;});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&menu.open){menu.open=false;menu.querySelector('summary').focus();}});
  accountRequest('profile').then(({name})=>{
    if(!name)return;
    const link=nav.querySelector('.account-link');
    const button=document.createElement('button');
    button.className='account-link';button.textContent=name.startsWith('google:')?'Sign out · Google':'Sign out · '+name;
    button.onclick=async()=>{await accountRequest('logout');location.assign('/account');};
    link.replaceWith(button);
  }).catch(()=>{});
})();

// One shared footer for the call desk, wallet and account pages.
document.addEventListener('DOMContentLoaded', () => {
  const footer = document.createElement('footer');
  footer.className = 'site-footer';
  footer.innerHTML = '<div class="footer-inner"><div><b>SwarSetu</b><p>Voice banking sandbox</p></div><nav aria-label="Footer"><a href="/">Call desk</a><a href="/bank" target="_blank" rel="noopener">Card approval ↗</a><a href="/account">Account</a><a href="/operator" target="_blank" rel="noopener">Operator inbox ↗</a></nav><a class="back-top" href="#site-nav">Back to top ↑</a></div>';
  document.body.append(footer);
});
