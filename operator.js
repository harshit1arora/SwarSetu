const get=id=>document.getElementById(id);
let key='',timer,signature='';
// Words in the navbar language (site.js); the English text is the fallback.
const word=(id,english)=>window.swarT?swarT(id,english):english;
const issueWords={'General assistance':'issueGeneral','Lost debit card':'issueLost','Banking assistance':'issueBanking','Transaction dispute review':'issueDispute'};
const capital=text=>String(text||'').charAt(0).toUpperCase()+String(text||'').slice(1);
async function load(action='inbox',values={}){
  const credential=key;
  const res=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key,...values})});
  const data=await res.json();
  if(credential!==key)return;
  if(!res.ok)throw Error(data.error);
  get('unlock').hidden=true; get('queue').hidden=false;
  get('message').textContent=data.cases.length?'':word('noCases','No cases yet.');
  const next=JSON.stringify(data.cases);
  if(next===signature)return;
  signature=next;
  get('cases').replaceChildren();
  for(const item of data.cases){
    const card=document.createElement('article'),title=document.createElement('h2'),info=document.createElement('p');
    title.textContent=item.ref;
    const language=SWAR_LANGUAGES[item.language]?.name || item.language;
    info.textContent=[language,issueWords[item.issue]?word(issueWords[item.issue],item.issue):item.issue,word('stage'+item.stage,item.stage),
      word('cardRequest','Card request')+': '+word('state'+capital(item.state),item.state),
      item.last4&&word('ending','Ending')+' '+item.last4,item.receipt&&word('receiptLabel','Receipt')+' '+item.receipt].filter(Boolean).join(' · ');
    card.append(title,info);
    if(item.stage!=='Resolved'){
      const btn=document.createElement('button');
      btn.textContent=item.stage==='Open'?word('claim','Claim case'):word('resolve','Resolve case');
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
// A new navbar language redraws the open inbox with the new words.
document.addEventListener('swar-language',()=>{if(!key)return;signature='';load().catch(e=>get('message').textContent=e.message);});
get('lock').onclick=()=>{key='';signature='';clearInterval(timer);get('cases').replaceChildren();get('queue').hidden=true;get('unlock').hidden=false;get('message').textContent='';};
