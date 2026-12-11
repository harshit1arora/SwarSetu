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
  const next=JSON.stringify([data.cases,data.interactions]);
  if(next===signature)return;
  signature=next;
  get('cases').replaceChildren();
  const overview=document.createElement('p');
  overview.textContent=data.cases.filter(c=>c.stage!=='Resolved').length+' unresolved cases · '+data.repeatedClarifications+' recent calls with repeated clarification';
  get('cases').append(overview);
  const calls=document.createElement('details'),heading=document.createElement('summary');
  heading.textContent='Recent interaction records';calls.append(heading);
  for(const item of data.interactions||[]){
    const trace=document.createElement('details'),label=document.createElement('summary');
    label.textContent=item.id;trace.append(label);
    for(const event of item.events){
      const entry=document.createElement('p');
      entry.textContent=[new Date(event.created*1000).toLocaleTimeString(),event.event,event.detail].filter(Boolean).join(' · ');
      trace.append(entry);
    }
    calls.append(trace);
  }
  get('cases').append(calls);
  for(const item of data.cases){
    const card=document.createElement('article'),title=document.createElement('h2'),info=document.createElement('p');
    title.textContent=item.ref;
    const language=SWAR_LANGUAGES[item.language]?.name || item.language;
    info.textContent=[language,item.issue,item.stage,'Card request: '+item.state,item.last4&&'Ending '+item.last4,item.receipt&&'Receipt '+item.receipt].filter(Boolean).join(' · ');
    card.append(title,info);
    const trace=document.createElement('details'),summary=document.createElement('summary');
    summary.textContent='Interaction evidence · '+item.clarifications+' clarifications';
    trace.append(summary);
    for(const event of item.events||[]){
      const entry=document.createElement('p');
      entry.textContent=[new Date(event.created*1000).toLocaleTimeString(),event.event,event.detail].filter(Boolean).join(' · ');
      trace.append(entry);
    }
    card.append(trace);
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
