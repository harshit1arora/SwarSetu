// One transport at a time. Banking state always belongs to the signed-in desk.
window.DeskAudio = (() => {
  const el=id=>document.getElementById(id);
  const bars=id=>Array.from({length:32},()=>el(id).appendChild(document.createElement('i')));
  const mic=bars('mic-level'), agent=bars('agent-level');
  function draw(nodes,level){
    nodes.forEach((node,i)=>{
      const v=typeof level==='number'?level*(.55+.45*Math.sin(i*2+performance.now()/95)):level[i];
      node.style.transform='scaleY('+Math.max(.08,Math.min(1,v))+')';
    });
  }
  return {
    begin(){el('live-call').hidden=false;},
    stop(){el('live-call').hidden=true;draw(mic,0);draw(agent,0);},
    mic:value=>draw(mic,Math.min(1,value*10)),
    level:value=>draw(agent,Math.min(1,value))
  };
})();
