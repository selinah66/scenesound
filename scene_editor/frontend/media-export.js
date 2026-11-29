/* All media processing stays in this browser. No footage or audio is uploaded. */
(() => {
  'use strict';
  const abortError = () => new DOMException('Export cancelled.', 'AbortError');
  const check = signal => { if (signal?.aborted) throw abortError(); };
  const mp4Type = () => typeof MediaRecorder === 'undefined' ? null : ['video/mp4;codecs=avc1.42E01E,mp4a.40.2','video/mp4;codecs=avc1,mp4a.40.2','video/mp4'].find(t => MediaRecorder.isTypeSupported(t));
  async function decodeOriginal(file) {
    const Context = window.OfflineAudioContext || window.webkitOfflineAudioContext;
    const context = new Context(2,1,44100);
    return context.decodeAudioData(await file.arrayBuffer());
  }
  async function renderAudio(entries, duration, signal, compress=true) {
    check(signal);
    const Context = window.OfflineAudioContext || window.webkitOfflineAudioContext;
    const context = new Context(2, Math.max(1,Math.ceil(duration*44100)), 44100);
    const master = compress ? context.createDynamicsCompressor() : context.createGain();
    master.connect(context.destination);
    for (const entry of entries) {
      const source = context.createBufferSource(), gain = context.createGain();
      source.buffer = entry.buffer; gain.gain.value = entry.gain;
      source.connect(gain); gain.connect(master); source.start(entry.start || 0);
    }
    const result = await context.startRendering();
    check(signal); return result;
  }
  function wav(buffer) {
    const count=buffer.numberOfChannels, length=buffer.length, bytes=length*count*2;
    const output=new ArrayBuffer(44+bytes), view=new DataView(output);
    const word=(at,text)=>{for(let i=0;i<text.length;i++)view.setUint8(at+i,text.charCodeAt(i));};
    word(0,'RIFF');view.setUint32(4,36+bytes,true);word(8,'WAVE');word(12,'fmt ');
    view.setUint32(16,16,true);view.setUint16(20,1,true);view.setUint16(22,count,true);
    view.setUint32(24,buffer.sampleRate,true);view.setUint32(28,buffer.sampleRate*count*2,true);
    view.setUint16(32,count*2,true);view.setUint16(34,16,true);word(36,'data');view.setUint32(40,bytes,true);
    const channels=Array.from({length:count},(_,i)=>buffer.getChannelData(i));
    for(let i=0;i<length;i++)for(let c=0;c<count;c++)view.setInt16(44+(i*count+c)*2,Math.max(-1,Math.min(1,channels[c][i]))*32767,true);
    return new Blob([output],{type:'audio/wav'});
  }
  function mp3(buffer,signal,progress=()=>{}) {
    check(signal);
    return new Promise((resolve,reject)=>{
      const worker=new Worker('./mp3-worker.js');
      const clean=()=>{worker.terminate();signal?.removeEventListener('abort',cancel);};
      const cancel=()=>{clean();reject(abortError());};
      signal?.addEventListener('abort',cancel,{once:true});
      worker.onerror=()=>{clean();reject(new Error('MP3 encoder could not load. Refresh the page and try again.'));};
      worker.onmessage=event=>{
        if(event.data.type==='progress')progress(event.data.value);
        if(event.data.type==='done'){clean();resolve(event.data.blob);}
        if(event.data.type==='error'){clean();reject(new Error(event.data.message));}
      };
      const channels=Array.from({length:buffer.numberOfChannels},(_,i)=>buffer.getChannelData(i).slice().buffer);
      worker.postMessage({channels,sampleRate:buffer.sampleRate},channels);
    });
  }
  async function mp4(url,buffer,signal,progress=()=>{}) {
    const mimeType=mp4Type();if(!mimeType)throw new Error('This browser cannot encode MP4. Try a current Chrome or Safari browser.');
    check(signal);
    const Context=window.AudioContext||window.webkitAudioContext,context=new Context();
    let video,stream,recorder,source,animation,timer,guard,abortHandler;
    try {
      await context.resume();check(signal);
      video=document.createElement('video');video.muted=true;video.playsInline=true;video.preload='auto';video.src=url;
      await new Promise((resolve,reject)=>{
        const stop=()=>{clearTimeout(timeout);signal?.removeEventListener('abort',cancel);video.onloadeddata=null;video.onerror=null;};
        const cancel=()=>{stop();reject(abortError());};
        const timeout=setTimeout(()=>{stop();reject(new Error('The source video could not be loaded for export.'));},12000);
        video.onloadeddata=()=>{stop();resolve();};video.onerror=()=>{stop();reject(new Error('The source video is not playable for export.'));};signal?.addEventListener('abort',cancel,{once:true});video.load();
      });
      check(signal);
      const canvas=document.createElement('canvas'),scale=Math.min(1,1920/video.videoWidth,1080/video.videoHeight);
      canvas.width=Math.max(2,Math.round(video.videoWidth*scale/2)*2);canvas.height=Math.max(2,Math.round(video.videoHeight*scale/2)*2);
      const drawing=canvas.getContext('2d',{alpha:false});drawing.drawImage(video,0,0,canvas.width,canvas.height);
      const destination=context.createMediaStreamDestination();source=context.createBufferSource();source.buffer=buffer;source.connect(destination);
      stream=new MediaStream([...canvas.captureStream(30).getVideoTracks(),...destination.stream.getAudioTracks()]);
      recorder=new MediaRecorder(stream,{mimeType,videoBitsPerSecond:5000000,audioBitsPerSecond:192000});
      const chunks=[];
      const finished=new Promise((resolve,reject)=>{
        recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
        recorder.onerror=()=>reject(new Error('MP4 encoding failed. Try a shorter clip.'));
        recorder.onstop=()=>signal?.aborted?reject(abortError()):chunks.length?resolve(new Blob(chunks,{type:'video/mp4'})):reject(new Error('The browser produced an empty MP4.'));
        abortHandler=()=>{video.pause();if(recorder.state!=='inactive')recorder.stop();else reject(abortError());};signal?.addEventListener('abort',abortHandler,{once:true});
      });
      recorder.start(200);
      const duration=video.duration;
      const draw=()=>{drawing.drawImage(video,0,0,canvas.width,canvas.height);progress(Math.min(1,video.currentTime/duration));animation=requestAnimationFrame(draw);};draw();
      await video.play();source.start();
      const finish=()=>{if(recorder.state!=='inactive')recorder.stop();};video.onended=finish;
      timer=setInterval(()=>{if(video.ended||video.currentTime>=duration-.025)finish();},80);
      guard=setTimeout(()=>{if(recorder.state!=='inactive'){recorder.stop();video.pause();}},Math.max(15000,(duration+12)*1000));
      return await finished;
    } finally {
      clearInterval(timer);clearTimeout(guard);cancelAnimationFrame(animation);signal?.removeEventListener('abort',abortHandler);
      if(recorder&&recorder.state!=='inactive'){try{recorder.stop();}catch(_){}}
      if(source){try{source.stop();}catch(_){}source.disconnect();}
      stream?.getTracks().forEach(t=>t.stop());if(video){video.pause();video.removeAttribute('src');video.load();}await context.close();
    }
  }
  window.SceneSoundMedia={decodeOriginal,renderAudio,wav,mp3,mp4,mp4Type};
})();
