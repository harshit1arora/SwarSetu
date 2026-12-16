// Anonymous, bounded counters for this browser tab. No transcripts, IDs or financial values.
const JourneyStats=(()=>{
 const key='swarsetu.metrics.v1';
 const blank=()=>({requests:0,clarify:0,unsupported:0,warnings:0,calls:0,escalations:0,
   reads:0,approved:0,attempts:0,arrivals:0,failures:0,priced:0,unpriced:0,cost:0,
   languageOK:0,languageN:0,intentOK:0,intentN:0,api:[],audio:[],guide:[]});
 let m=blank(),route=null,escalated=false,read=false;
 const panel=document.getElementById('audit-panel');
 const container=document.createElement('section');
 container.id='journey-stats';
 if(panel)panel.querySelector('#audit-info').after(container);
 try{
   const saved=JSON.parse(sessionStorage.getItem(key));
   if(saved){
     for(const k of Object.keys(m)){
       if(Array.isArray(m[k]))m[k]=Array.isArray(saved[k])?saved[k].filter(Number.isFinite).slice(-100):[];
       else if(Number.isFinite(saved[k])&&saved[k]>=0)m[k]=saved[k];
     }
     route=saved.route;
   }
 }catch{}
 function save(){
   try{sessionStorage.setItem(key,JSON.stringify({...m,route}));}catch{}
   if(panel)draw();
 }
 function count(k){if(Object.hasOwn(m,k)&&typeof m[k]==='number'){m[k]++;save();}}
 function mark(k,ms){
   if(!Number.isFinite(ms)||ms<0)return;
   const a=m[k];a.push(Math.round(ms));if(a.length>100)a.shift();save();
 }
 function navigate(path){
   if(!/^\/(?:desk|bank|account|history|profile|explore)(?:[?#].*)?$/.test(path))return;
   route={path,at:Date.now()};count('attempts');
 }
 function arrived(){
   if(!route)return;
   if(Date.now()-route.at>300000){route=null;save();return;}
   if(route.path!==location.pathname+location.search+location.hash&&route.path!==location.pathname)return;
   if(location.hash&&!document.getElementById(location.hash.slice(1)))return;
   route=null;count('arrivals');
 }
 document.addEventListener('DOMContentLoaded',arrived);
 window.addEventListener('hashchange',arrived);
 function start(){escalated=false;read=false;count('calls');}
 function turn(r,ms){
   mark('api',ms);
   m.requests++;
   if(r.intent==='clarify')m.clarify++;
   if(['unsupported','unavailable','not_in_kb'].includes(r.intent))m.unsupported++;
   if(r.intent==='fraud_warning')m.warnings++;
   if(!read&&['balance','loan','fd','credit','transactions','summary'].includes(r.intent)){read=true;m.reads++;}
   if(!escalated&&(r.intent==='handoff'||r.handoff)){escalated=true;m.escalations++;}
   review('intent',r.intent);
   save();
 }
 async function provider(url,options){
   let response;
   try{response=await fetch(url,options);}
   catch(e){if(e.name!=='AbortError')count('failures');throw e;}
   if(!response.ok){count('failures');return response;}
   const raw=response.headers?.get('X-Voice-Cost-INR');
   if(raw!=null&&Number.isFinite(Number(raw))&&Number(raw)>=0){
     m.cost+=Number(raw);m.priced++;save();
   }else if(response.headers?.get('X-SwarSetu-Audio')!=='local-choice')count('unpriced');
   return response;
 }
 const percent=(a,b)=>b?Math.round(100*a/b)+'% ('+a+'/'+b+')':'—';
 const timing=a=>{
   if(!a.length)return '—';
   const s=[...a].sort((a,b)=>a-b);
   return [0.5,0.95].map(q=>s[Math.ceil(q*s.length)-1]).join(' / ')+' ms';
 };
 const grid=document.createElement('dl');
 const detail=document.createElement('details');
 const heading=document.createElement('summary');
 heading.textContent='Session analytics';
 const info=document.createElement('p');
 info.textContent='This tab only · Accuracy uses your ratings. Timings show median / p95 of the last 100 samples. A dash means no data.';
 const reset=document.createElement('button');
 reset.type='button';reset.textContent='Clear metrics';
 reset.onclick=()=>{m=blank();route=null;container.querySelectorAll(".rating").forEach(n=>n.remove());save();};
 detail.append(heading,info,grid,reset);
 container.append(detail);
 function review(type,value){
   if(!panel||!value)return;
   container.querySelector('[data-review="'+type+'"]')?.remove();
   const row=document.createElement('div');
   row.className='rating';row.dataset.review=type;
   const label=document.createElement('span');
   label.textContent=(type==='language'?'Language':'Intent')+' · '+value+' — correct?';
   row.append(label);
   for(const ok of [true,false]){
     const btn=document.createElement('button');
     btn.type='button';btn.textContent=ok?'Yes':'No';
     btn.onclick=()=>{if(ok)m[type+'OK']++;m[type+'N']++;row.remove();save();};
     row.append(btn);
   }
   detail.insertBefore(row,reset);
 }
 function draw(){
   const entries=[
     ['Language accuracy',percent(m.languageOK,m.languageN)],['Intent accuracy',percent(m.intentOK,m.intentN)],
     ['Navigation completed',percent(m.arrivals,m.attempts)],['Clarifications',percent(m.clarify,m.requests)],
     ['Unsupported questions',m.unsupported],['Saathi speech to text',timing(m.guide)],['Turn API',timing(m.api)],['Speech end to audio',timing(m.audio)],
     ['Calls with successful lookup',m.reads],['Approved actions',m.approved],['Fraud warnings',m.warnings],
     ['Human escalation',percent(m.escalations,m.calls)],['Speech request failures',m.failures],
     ['Estimated voice cost',m.priced?'₹'+m.cost.toFixed(4)+(m.unpriced?' (partial)':''):'Not configured'],
     ['Priced / unpriced requests',m.priced+' / '+m.unpriced]];
   grid.replaceChildren(...entries.flatMap(([k,v])=>{
     const dt=document.createElement('dt'),dd=document.createElement('dd');
     dt.textContent=k;dd.textContent=v;return [dt,dd];
   }));
 }
 function language(code){
   if(!Object.hasOwn(SWAR_LANGUAGES,code))return;
   if(panel)review('language',SWAR_LANGUAGES[code].name);
   else sessionStorage.setItem('last-detected-language',code);
 }
 if(panel){
   const code=sessionStorage.getItem('last-detected-language');
   sessionStorage.removeItem('last-detected-language');
   if(code)language(code);
   draw();
 }
 return {count,mark,navigate,start,turn,provider,language};
})();
