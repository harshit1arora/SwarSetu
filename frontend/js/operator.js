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
  void intelligence();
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
    ['Fraud warnings',events.filter(e=>e.event==='fraud_warning').length],
    ['Backend p50',timings.length?Math.ceil(timings[Math.ceil(.5*timings.length)-1])+' ms':'—'],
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
  const stats=document.createElement('p');
  stats.textContent=timings.length+' timed turns across recent calls · excludes network and audio';
  get('cases').append(stats);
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
get('lock').onclick=()=>{reportPanel.replaceChildren();lastRequest=0;hangup?.();key='';signature='';clearInterval(timer);get('cases').replaceChildren();get('queue').hidden=true;get('unlock').hidden=false;get('message').textContent='';};

// Operator only. Redraw on the report clock, independently of the inbox signature.
const reportPanel=document.createElement('section');
reportPanel.style.cssText='padding:clamp(14px,3vw,30px);border:1px solid #ce995655;border-radius:24px;margin:18px 0;background:linear-gradient(130deg,#e88c2914,transparent);overflow-wrap:anywhere';
get('queue').prepend(reportPanel);
let lastRequest=0;
async function intelligence(){
  if(!key||Date.now()-lastRequest<10000||document.hidden)return;
  lastRequest=Date.now();
  const credential=key;
  try{
    const res=await fetch('/api/intelligence',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key})});
    if(!res.ok)throw Error();
    const r=await res.json();
    if(!key||key!==credential)return;
    const make=(type,text,parent=reportPanel)=>{
      const element=document.createElement(type);element.textContent=text;parent.append(element);return element;
    };
    reportPanel.replaceChildren();
    make('small','OPERATIONS   /   '+new Date(r.updated*1000).toLocaleTimeString());
    make('h2','SwarSetu Intelligence');
    make('p','Last seven days · latest 1,000 calls and 50,000 events · active within 15 minutes');
    const grid=make('div','');
    grid.style.cssText='display:grid;grid-template-columns:repeat(auto-fit,minmax(min(150px,100%),1fr));gap:10px;margin:18px 0';
    for(const [label,value,unit=''] of [
      ['Active calls',r.active],['Calls',r.calls],['Autonomous completion',r.autonomousPct,'%'],
      ['Verified answers',r.verifiedPct,'%'],['Withheld answers',r.withheld],['Fraud alerts',r.fraud],
      ['Reviewed intents',r.reviewed],['Intent match',r.intentAccuracy,'%'],['Rate per call',r.rateINR,' INR'],['Escalations',r.escalated],['Failed actions',r.failedActions],['Avg. duration',r.averageSeconds,'s'],
      ['Voice samples',r.audioSamples],['First audio · median',r.firstMedianMs,' ms'],['First audio · P95',r.firstP95Ms,' ms'],
      ['Full reply · P95',r.completeP95Ms,' ms'],['Interruptions',r.interruptedPct,'%'],
      ['Estimated cost',r.estimatedINR,' INR'],['Per completion',r.perResolutionINR,' INR']
    ]){
      const tile=make('div','',grid);
      tile.style.cssText='display:grid;align-content:space-between;gap:12px;padding:16px;border-radius:14px;border:1px solid #b59f8844;background:#fff1';
      make('small',label,tile);
      make('strong',value==null?'—':value+unit,tile).style.fontSize='1.6rem';
    }
    make('small','Completion is a proxy for ended calls with a verified answer or approval and no handoff or cancellation. Verification covers checked and withheld replies. Interruptions include deliberate barge-ins. Dashes mean insufficient data.');
    for(const [title,lines] of [
      ['Language performance',Object.entries(r.languages).map(([lang,d])=>lang+' · '+d.calls+' calls · '+(d.verified||0)+' verified · '+(d.withheld||0)+' withheld')],
      ['Daily calls · UTC',Object.entries(r.days).sort().map(([day,count])=>day+' · '+count)],
      ['Escalations',Object.entries(r.reasons).map(([why,n])=>why+' · '+n)],
      ['Speech provider · reporting worker',Object.entries(r.providers).map(([p,d])=>p+' · '+d.success+' successful · '+d.failures+' failures'+(d.paused?' · paused':''))],
      ['Live decision timeline',r.timeline.map(([at,lang,i])=>new Date(at*1000).toLocaleTimeString()+' · '+lang+' · '+i)]
    ]){
      const box=make('details','');box.style.margin='12px 0';make('summary',title,box);
      for(const text of lines.length?lines:['No observations'])make('p',text,box);
    }
    const button=make('button','Download report ↓');button.type='button';
    button.onclick=()=>{
      const link=document.createElement('a');
      link.href=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:'application/json'}));
      link.download='swarsetu-'+r.updated+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),3000);
    };
  }catch{if(key===credential)reportPanel.textContent='Report unavailable. Retrying automatically.';}
}
