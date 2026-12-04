const $=id=>document.getElementById(id);
let current;
async function historyAPI(action,data={}){
  const res=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  if(res.status===403){location.replace('/account');throw Error('Sign in to see your history.');}
  if(!res.ok)throw Error('Could not load this conversation.');
  return res.json();
}
async function show(chat){
  current=chat.id;
  $('history-title').textContent=chat.title || 'Conversation';
  $('history-log').replaceChildren();$('history-status').textContent='Loading…';
  const data=await historyAPI('transcript',{call:chat.id});
  if(current!==chat.id)return;
  $('history-status').textContent=data.messages.length?'':'No messages in this chat.';
  for(const item of data.messages){
    const message=document.createElement('article'),label=document.createElement('strong'),body=document.createElement('p');
    label.textContent=({caller:'You',assistant:'SwarSetu',receipt:'Block receipt'})[item.role];body.textContent=item.body;message.append(label,body);
    if(item.url){const a=document.createElement('a');a.textContent=item.source;a.href=item.url;a.target='_blank';a.rel='noopener';message.append(a);}
    $('history-log').append(message);
  }
}
historyAPI('history').then(({chats})=>{
  if(!chats.length)$('history-status').textContent='Your first conversation will appear here.';
  for(const chat of chats){
    const b=document.createElement('button');b.className='history-entry light';
    const title=document.createElement('b'),meta=document.createElement('small');
    title.textContent=chat.title||'New chat';meta.textContent=new Date(chat.created*1000).toLocaleString()+' · '+SWAR_LANGUAGES[chat.lang].name;
    b.append(title,meta);b.onclick=()=>show(chat).catch(e=>$('history-status').textContent=e.message);$('chats').append(b);
  }
  if(chats.length)return show(chats[0]);
}).catch(e=>$('history-status').textContent=e.message);
