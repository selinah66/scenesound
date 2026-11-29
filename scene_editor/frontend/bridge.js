/* The same message protocol as Annie's mood-map component. No API key enters here. */
(() => {
  'use strict';
  const embedded=parent!==window,queue=[],seen=new Set();let inFlight=null,ready=false,lastHeight=0;
  const send=(type,data={})=>parent.postMessage({isStreamlitMessage:true,type:'streamlit:'+type,...data},'*');
  function height(){if(!embedded||!ready)return;const editing=!document.getElementById('editor-screen')?.hidden;const value=editing&&innerWidth>950?Math.max(940,Math.min(1150,screen.availHeight-140)):Math.max(800,document.body.offsetHeight+5);if(Math.abs(value-lastHeight)>2){lastHeight=value;send('setFrameHeight',{height:value});}}
  function flush(){if(!ready||inFlight||!queue.length)return;inFlight=queue.shift();send('setComponentValue',{value:inFlight,dataType:'json'});}
  const bridge={config:{connected:false,configured:false},send(action,data={}){if(!embedded)throw new Error('Open the Streamlit app to use its server-side generation connection.');const event={id:crypto.randomUUID(),action,...data};queue.push(event);flush();return event.id;}};
  window.SceneSoundBridge=bridge;
  window.addEventListener('message',event=>{
    if(event.source!==parent||event.data?.type!=='streamlit:render')return;
    ready=true;bridge.config={...event.data.args.config,connected:true};window.dispatchEvent(new CustomEvent('scenesound:config',{detail:bridge.config}));
    const response=event.data.args.response;
    if(response){if(response.id===inFlight?.id)inFlight=null;if(!seen.has(response.id)){seen.add(response.id);window.dispatchEvent(new CustomEvent('scenesound:response',{detail:response}));}}
    flush();height();
  });
  if(embedded){send('componentReady',{apiVersion:1});new ResizeObserver(height).observe(document.body);window.addEventListener('resize',height);}
})();
