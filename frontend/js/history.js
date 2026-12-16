const $=id=>document.getElementById(id);
let current, list=[], requestVersion=0, loaded=false;
const pack=()=>SWAR_LANGUAGES[$('site-language').value];
async function historyAPI(action,data={}){
  const res=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  if(res.status===403){location.replace('/account');throw Error();}
  if(!res.ok)throw Error();
  return res.json();
}
function element(tag,text){
  const node=document.createElement(tag);
  node.textContent=text;
  return node;
}
function formatTime(seconds){
  return new Date(seconds*1000).toLocaleString(pack().locale);
}
async function show(chat){
  current=chat;
  const version=++requestVersion;
  const panel=$('history-log'), p=pack();
  $('history-title').textContent=chat.title || p.conversation;
  panel.replaceChildren();
  $('history-status').textContent=p.ui.processing;
  try {
    const data=await historyAPI('transcript',{call:chat.id,lang:$('site-language').value});
    if(version!==requestVersion)return;
    $('history-status').textContent=data.messages.length?'':p.ui.empty;
    LiveDesk.summary(panel,chat.id,$('site-language').value,historyAPI);
    if(data.recap){
      const recap=element('article','');recap.className='receipt-summary';
      recap.append(element('h3',data.recap.title),element('p',data.recap.topics.join(' · ')));
      panel.append(recap);
    }
    if(data.block){
      const block=data.block, summary=document.createElement('article');
      summary.className='receipt-summary';
      const guide=element('a',p.ui.replace+' ↗');
      guide.href=block.guidance.url;guide.target='_blank';guide.rel='noopener';
      summary.append(element('h3',p.ui.blocked+' · •••• '+block.last4),
        element('p',p.ui.receipt+' · '+block.receipt));
      if(block.created)summary.append(element('time',formatTime(block.created)));
      summary.append(element('p',block.guidance.text),guide);
      panel.append(summary);
    }
    for(const item of data.messages){
      const message=document.createElement('article');
      message.append(element('strong',({caller:p.ui.you,assistant:'SwarSetu',receipt:p.ui.receipt})[item.role]),
        element('p',item.role==='receipt' && data.block?'•••• '+data.block.last4+' · '+data.block.receipt:item.body));
      if(item.source){const a=element(item.url?'a':'span',item.source);a.href=item.url;a.target='_blank';a.rel='noopener';message.append(a);}
      panel.append(message);
    }
  }catch{if(version===requestVersion)$('history-status').textContent=p.ui.again;}
}
function render(){
  const p=pack();
  document.querySelector('.history-heading').textContent=p.history;
  document.querySelector('.history-grid section h2').textContent=p.history;
  $('chats').replaceChildren();
  for(const chat of list){
    const b=document.createElement('button');
    b.className='history-entry light';
    b.append(element('b',chat.title||p.newChat),element('small',[formatTime(chat.created),SWAR_LANGUAGES[chat.lang].name,chat.state==='succeeded'?(chat.operation||p.ui.blocked):''].filter(Boolean).join(' · ')));
    b.onclick=()=>show(chat);
    $('chats').append(b);
  }
  if(current||list.length)show(current||list[0]);
  else{$('history-title').textContent=p.conversation;$('history-status').textContent=loaded?p.ui.empty:p.ui.processing;}
}
$('site-language').addEventListener('change',render);
render();
historyAPI('history').then(({chats})=>{list=chats;loaded=true;render();}).catch(()=>$('history-status').textContent=pack().ui.again);
