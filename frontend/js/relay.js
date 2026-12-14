// Only after both parties opt in. Optional short-lived TURN credentials.
window.startRelay = function(send, operator, invite, finish) {
  const pc=new RTCPeerConnection({iceServers:[]});
  const audio=new Audio();
  let token=invite?.token, stream, closed=false, polling=false, timer;
  const done=()=>{
    if(closed)return;
    closed=true;
    clearInterval(timer);
    stream?.getTracks().forEach(track=>track.stop());
    pc.close();
    audio.srcObject=null;
    if(token)send({signal:'leave',token}).catch(()=>{});
    window.removeEventListener('pagehide',done);
    finish();
  };
  window.addEventListener('pagehide',done);
  pc.ontrack=e=>{
    audio.srcObject=e.streams[0];
    audio.play().catch(done);
  };
  pc.onconnectionstatechange=()=>{
    if(['disconnected','failed','closed'].includes(pc.connectionState))done();
  };
  async function setup(){
    const {iceServers}=await send({signal:'ice'});
    if(closed)return;
    if(iceServers?.length)pc.setConfiguration({iceServers});
    stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true}});
    if(closed){stream.getTracks().forEach(t=>t.stop());return;}
    stream.getTracks().forEach(track=>pc.addTrack(track,stream));
    if(!operator)await pc.setRemoteDescription({type:'offer',sdp:invite.sdp});
    await pc.setLocalDescription(operator?await pc.createOffer():await pc.createAnswer());
    const until=Date.now()+3500;
    while(!closed && pc.iceGatheringState!=='complete' && Date.now()<until)
      await new Promise(resolve=>setTimeout(resolve,50));
    if(closed)return;
    const response=await send({signal:operator?'offer':'answer',token,sdp:pc.localDescription.sdp});
    if(operator)token=response.token;
    if(closed){await send({signal:'leave',token});return;}
    const timeout=Date.now()+85000;
    timer=setInterval(async()=>{
      if(polling||closed)return;
      polling=true;
      try{
        if(Date.now()>timeout && pc.connectionState!=='connected')return done();
        const state=await send({signal:'poll'});
        if(closed||state.token!==token)return done();
        if(operator && state.sdp && !pc.remoteDescription)
          await pc.setRemoteDescription({type:'answer',sdp:state.sdp});
      }catch{done();}finally{polling=false;}
    },2000);
  }
  setup().catch(done);
  return done;
};
