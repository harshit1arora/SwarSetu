const get=id=>document.getElementById(id);
let key='',timer,signature='';
async function load(action='inbox',values={}){
  const credential=key;
  const res=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key,...values})});
  const data=await res.json();
  if(credential!==key)return;
  if(!res.ok)throw Error(data.error);
  get('unlock').hidden=true; get('queue').hidden=false;
  get('message').textContent=data.cases.length?'':'No cases yet.';
  const next=JSON.stringify(data.cases);
  if(next===signature)return;
  signature=next;
  get('cases').replaceChildren();
  for(const item of data.cases){
    const card=document.createElement('article'),title=document.createElement('h2'),info=document.createElement('p');
    title.textContent=item.ref;
    const language=({hi:'Hindi',en:'English',mix:'Hinglish'})[item.language];
    info.textContent=[language,item.issue,item.stage,'Card request: '+item.state,item.last4&&'Ending '+item.last4,item.receipt&&'Receipt '+item.receipt].filter(Boolean).join(' · ');
    card.append(title,info);
    if(item.stage!=='Resolved'){
      const btn=document.createElement('button');
      btn.textContent=item.stage==='Open'?'Claim case':'Resolve case';
      btn.onclick=async()=>{btn.disabled=true;try{await load('case-update',{ref:item.ref,stage:item.stage});}catch(e){get('message').textContent=e.message;btn.disabled=false;}};
      card.append(btn);
    }
    get('cases').append(card);
  }
}
get('unlock').onsubmit=async e=>{
  e.preventDefault();key=get('key').value;
  try{await load();get('key').value='';clearInterval(timer);timer=setInterval(()=>load().catch(e=>get('message').textContent=e.message),3000);}
  catch(err){get('message').textContent=err.message;}
};
get('lock').onclick=()=>{key='';signature='';clearInterval(timer);get('cases').replaceChildren();get('queue').hidden=true;get('unlock').hidden=false;get('message').textContent='';};
