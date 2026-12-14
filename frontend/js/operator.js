const get=id=>document.getElementById(id);
let hangup;
let key='',timer,signature='';
function describeEvent(event){
  if(event.event!=='decision')return event.detail;
  try{
    const d=JSON.parse(event.detail);
    return [d.lang,d.intent,d.risk,d.outcome,d.source].filter(Boolean).join(' · ');
  }catch{return 'Decision unavailable';}
}
function frictionReport(f){
  // Built server-side from the audit log only: masked questions, prompts, teams and turn counts.
  const box=document.createElement('details'),heading=document.createElement('summary');
  heading.textContent='Friction report';box.append(heading);box.open=true;
  const r=f.repeatedClarifications;
  if(r){const line=document.createElement('p');line.textContent='Calls with 2+ failed clarifications: '+r.calls+' of '+r.of+' ('+r.share+'%)';box.append(line);}
  const sections=[
    ['Top unresolved questions',f.unresolved,x=>x.question+' · '+x.count],
    ['Most repeated clarifications',f.clarifications,x=>x.prompt+' · '+x.count],
    ['Transfers by team',f.transfers,x=>x.team+' · '+x.count],
    ['Transfer reasons',f.transferReasons,x=>x.reason+' · '+x.count],
    ['Average turns per journey',f.journeys,x=>x.journey+' · '+x.averageTurns+' turns · '+x.calls+' calls']
  ];
  for(const [title,rows,text] of sections){
    const h=document.createElement('h3'),list=document.createElement('ol');
    h.textContent=title;
    for(const row of rows||[]){const li=document.createElement('li');li.textContent=text(row);list.append(li);}
    if(!(rows||[]).length){const li=document.createElement('li');li.textContent='None yet';list.append(li);}
    box.append(h,list);
  }
  return box;
}
async function load(action='inbox',values={}){
  const credential=key;
  const res=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key,...values})});
  const data=await res.json();
  if(credential!==key)return;
  if(!res.ok)throw Error(data.error);
  get('unlock').hidden=true; get('queue').hidden=false;
  get('message').textContent=data.cases.length?'':'No cases yet.';
  const next=JSON.stringify([data.cases,data.interactions,data.friction]);
  if(next===signature)return;
  signature=next;
  get('cases').replaceChildren();
  const overview=document.createElement('p');
  overview.textContent=data.cases.filter(c=>c.stage!=='Resolved').length+' unresolved cases · '+data.repeatedClarifications+' recent calls with repeated clarification';
  get('cases').append(overview);
  const events=(data.interactions||[]).flatMap(call=>call.events);
  const turns=events.filter(e=>e.ms>0&&!['approve','decline','retry','end'].includes(e.event));
  const timings=turns.map(e=>e.ms).sort((a,b)=>a-b);
  const metrics=[
    ['Recent calls',data.interactions.length],
    ['Account lookups',events.filter(e=>e.event==='bank lookup').length],
    ['Cited answers',turns.filter(e=>['knowledge','kb','rates','recommendation'].includes(e.event)&&e.detail).length],
    ['Clarifications',events.filter(e=>e.event==='clarify').length],
    ['Denied requests',events.filter(e=>e.event==='denied').length],
    ['Support transfers',events.filter(e=>e.event==='transfer').length],
    ['Awaiting confirmation events',turns.filter(e=>e.event==='confirm').length],
    ['Financial checks failed',events.filter(e=>e.event==='guardrail').length],
    ['Backend p95',timings.length?Math.ceil(timings[Math.ceil(.95*timings.length)-1])+' ms':'—']
  ];
  const panel=document.createElement('dl');
  panel.className='trust-metrics';
  for(const [name,value] of metrics){
    const tile=document.createElement('div');
    const label=document.createElement('dt'),count=document.createElement('dd');
    label.textContent=name;count.textContent=value;
    tile.append(label,count);panel.append(tile);
  }
  get('cases').append(panel);
  const timed=data.interactions.flatMap(i=>i.events).filter(e=>e.ms>0 && !['approve','end','decline','retry'].includes(e.event));
  if(timed.length){
    const ms=timed.map(e=>e.ms).sort((a,b)=>a-b);
    const stats=document.createElement('p');
    stats.textContent='Recent backend events · '+ms.length+' timed · p95 '+Math.round(ms[Math.ceil(ms.length*.95)-1])+' ms · '+timed.filter(e=>e.event==='fraud_warning').length+' fraud warnings · excludes network and audio';
    get('cases').append(stats);
  }
  if(data.friction)get('cases').append(frictionReport(data.friction));
  const calls=document.createElement('details'),heading=document.createElement('summary');
  heading.textContent='Recent interaction records';calls.append(heading);
  for(const item of data.interactions||[]){
    const trace=document.createElement('details'),label=document.createElement('summary');
    label.textContent=item.id;trace.append(label);
    for(const event of item.events){
      const entry=document.createElement('p');
      entry.textContent=[new Date(event.created*1000).toLocaleTimeString(),event.event,describeEvent(event),event.ms?Math.round(event.ms)+" ms":""].filter(Boolean).join(' · ');
      trace.append(entry);
    }
    calls.append(trace);
  }
  get('cases').append(calls);
  for(const item of data.cases){
    const card=document.createElement('article'),title=document.createElement('h2'),info=document.createElement('p');
    title.textContent=item.ref;
    const language=SWAR_LANGUAGES[item.language]?.name || item.language;
    info.textContent=[language,item.team&&item.team+' team',item.issue,item.stage,'Card request: '+item.state,item.last4&&'Ending '+item.last4,item.receipt&&'Receipt '+item.receipt].filter(Boolean).join(' · ');
    card.append(title,info);
    if(item.summary){const context=document.createElement('p');context.className='case-summary';context.textContent=item.summary;card.append(context);}
    const trace=document.createElement('details'),summary=document.createElement('summary');
    summary.textContent='Interaction evidence · '+item.clarifications+' clarifications';
    trace.append(summary);
    for(const event of item.events||[]){
      const entry=document.createElement('p');
      entry.textContent=[new Date(event.created*1000).toLocaleTimeString(),event.event,describeEvent(event),event.ms?Math.round(event.ms)+" ms":""].filter(Boolean).join(' · ');
      trace.append(entry);
    }
    card.append(trace);
    if(item.stage==='Claimed'&&!hangup){
      const invite=document.createElement('button');
      invite.textContent='Invite to audio call';
      invite.onclick=()=>{
        if(hangup)return;
        const stop=document.createElement('button');
        stop.textContent='Disconnect operator audio';
        const request=async payload=>{
          const res=await fetch('/api/case-update',{method:'POST',headers:{'Content-Type':'application/json'},
            body:JSON.stringify({key,ref:item.ref,...payload})});
          if(!res.ok)throw Error('Audio unavailable');
          return res.json();
        };
        hangup=startRelay(request,true,null,()=>{
          hangup=null;stop.remove();signature='';
          get('message').textContent='Audio closed. The case remains in the inbox.';
        });
        stop.onclick=hangup;get('cases').before(stop);
      };
      card.append(invite);
    }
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
get('lock').onclick=()=>{hangup?.();key='';signature='';clearInterval(timer);get('cases').replaceChildren();get('queue').hidden=true;get('unlock').hidden=false;get('message').textContent='';};
