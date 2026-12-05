(() => {
  'use strict';
  const $=id=>document.getElementById(id), RATE=16000, KEY='scenesound-lana-editor-v2', ORIGINAL='original-audio';
  const SAMPLE='A person walks through a rainy alley at night, then stops at a door. Keep it uneasy and intimate.';
  const QUALITIES={'Ambience':['Sparse, soft and distant','Steady and textured','Dense, close and turbulent'],'Action & Foley':['Slow, light and distant','Measured, clear and close','Quick, sharp and insistent'],'Music':['Spacious, sustained notes','A measured rhythmic pulse','Tightly spaced, urgent pulses']};
  const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const clamp=(x,a,b)=>Math.max(a,Math.min(b,Number(x)||0)), round=x=>Math.round(x*10)/10;
  const clone=x=>JSON.parse(JSON.stringify(x));
  const defaults=()=>({version:2,hasProject:false,sample:false,fileName:'',mediaDuration:0,scene:'',duration:12,tone:-65,energy:-32,customMood:'',tracks:[],assets:[],edits:{},bins:['Tense','Calm','Melancholic','Other'],bin:'all',request:'all',selected:null,browsed:null,inspector:'clip',leftTab:'library',mode:'demo'});
  let state=defaults();
  try{const saved=JSON.parse(localStorage.getItem(KEY));if(saved?.version===2&&Array.isArray(saved.assets)&&Array.isArray(saved.tracks)&&saved.bins?.length)state=saved;}catch(_){}
  const originalDefaults=()=>({id:ORIGINAL,name:'Original audio',volume:100,mute:false,solo:false});
  state.original={...originalDefaults(),...state.original};
  state.binAliases=state.binAliases||{};
  let stage='upload', videoURL, file, intakeSample=state.sample, intakeDuration=state.mediaDuration, draftReview, suggestions=[], noticeTimer, saveTimer, uid=0;
  let suggestionDraft, openingProject=false, preferredPreviewSource='demo';
  let audio,master,playing=false,mode='mix',head=0,playStart=0,playOrigin=0,playEnd=0,frame,playTicket=0;
  let originalBuffer=null, originalMono=null, originalVersion=0, exportController=null;
  let serverConfig={connected:false,configured:false},renamingBin=null,moodRevision=0;
  const providerBuffers=new Map(),serverMoods=new Map();
  const sources=new Map(),sampleCache=new Map(),peakCache=new Map();
  const trackById=id=>id===ORIGINAL?state.original:state.tracks.find(t=>t.id===id),assetById=id=>state.assets.find(a=>a.id===id),selected=()=>trackById(state.selected);
  const playableTracks=()=>originalBuffer?[state.original,...state.tracks]:state.tracks;
  const audible=t=>!t.mute&&(!playableTracks().some(t=>t.solo)||t.solo);
  const active=t=>assetById(t?.activeTake), editFor=a=>state.edits[a.id]||(state.edits[a.id]={start:0,end:a.duration,fadeIn:0,fadeOut:0});
  const unique=prefix=>prefix+'-'+Date.now().toString(36)+'-'+(++uid);
  const moodName=(tone,energy)=>tone===0&&energy===0?'Neutral':energy>0?(tone<0?'Tense':'Exhilarating'):(tone<0?'Uneasy':'Peaceful');
  const labelForMood=direction=>direction.moodLabel || moodName(direction.tone,direction.energy);
  const mood=()=>labelForMood(state);
  const signed=x=>x<0?'−'+Math.abs(x):'+'+x;
  const clock=x=>String(Math.floor(x/60)).padStart(2,'0')+':'+(x%60).toFixed(1).padStart(4,'0');
  const total=()=>Math.max(1,state.mediaDuration||0,originalBuffer?.duration||0,state.duration,...state.tracks.map(t=>active(t)?.duration||0));
  function persist(){try{localStorage.setItem(KEY,JSON.stringify(state));$('save-label').textContent='Saved in this browser';}catch(_){$('save-label').textContent='Browser save unavailable';}}
  function persistSoon(){clearTimeout(saveTimer);saveTimer=setTimeout(persist,220);}
  function notice(text){$('notice').textContent=text;$('notice').hidden=false;clearTimeout(noticeTimer);noticeTimer=setTimeout(()=>$('notice').hidden=true,4300);}
  function positionDialog(element){
    // A Streamlit component can be taller than the visible phone screen.
    // Center dialogs in the visible part of that frame, below the host header.
    try{const frame=window.frameElement;if(!frame)return;const r=frame.getBoundingClientRect(),height=parent.innerHeight,top=Math.max(0,-r.top)+76,bottom=Math.min(innerHeight,height-r.top)-18;const available=Math.max(180,bottom-top);element.style.maxHeight=available+'px';element.style.overflow='auto';element.style.marginTop='0';element.style.marginBottom='0';element.style.top=Math.max(top,top+(available-Math.min(element.offsetHeight,available))/2)+'px';}catch(_){}
  }
  function openDialog(id){const element=$(id);if(element.showModal)element.showModal();else element.setAttribute('open','');positionDialog(element);}
  function closeDialog(id){if($(id).close)$(id).close();else $(id).removeAttribute('open');}
  function context(t){return JSON.stringify([state.scene,state.duration,state.tone,state.energy,state.customMood,t.name,t.notes,t.level,...(state.moodLabel?[state.moodLabel]:[])]);}
  function buildPrompt(t, direction=state){
    return [
      `Create only an isolated ${t.category.toLowerCase()} layer: ${t.name}.`,
      t.notes,
      `Performance: ${QUALITIES[t.category][t.level]}.`,
      `Scene: ${direction.scene}`,
      `Mood: ${labelForMood(direction)}. ${direction.customMood}`.trim(),
      `Target duration: ${direction.duration} seconds.`,
      'Exclude unrelated sound layers, dialogue, and vocals unless specifically requested.',
    ].filter(Boolean).join('\n');
  }
  function snapshot(t){return {prompt:t.prompt,scene:state.scene,duration:state.duration,tone:state.tone,energy:state.energy,mood:mood(),customMood:state.customMood,level:t.level,notes:t.notes,name:t.name,category:t.category};}
  function suggestionsFor(direction){
    const {scene,duration,tone,energy,customMood}=direction;
    const {requested,excluded}=window.SceneSoundDirection.layerIntent(scene);
    const moodLabel=labelForMood(direction);
    const ambience = [
      [/\bcloset\b.*\b(?:outdoors?|outside)\b/is, 'Closet to outdoors', 'Follow the change from the enclosed closet to the outdoor setting.'],
      [/\b(?:rain(?:y|ing)?|storms?|thunder)\b/i, 'Rain ambience', 'Match the rain and surface described in the scene.'],
      [/\b(?:forest|woods|trees?|birds?)\b/i, 'Woodland ambience', 'Use the outdoor details in the description for a continuous background.'],
      [/\b(?:beach|ocean|waves?|sea|shore)\b/i, 'Shoreline ambience', 'Match the water and wind in the scene.'],
      [/\b(?:city|streets?|traffic|alley)\b/i, 'Street ambience', 'Use the location and activity in the description for the background.'],
      [/\b(?:cafe|café|restaurant|kitchen|room)\b/i, 'Indoor ambience', 'Match the size, activity, and acoustics of the setting.'],
    ].find(([pattern])=>pattern.test(scene));
    const action = [
      [/\b(?:stomp\w*|footsteps?)\b.*\b(?:trash bag|bin)\b/is, 'Stomping and bag rustle', 'Follow the footsteps, door, and bag handling described in the scene.'],
      [/\b(?:footsteps?|walk(?:s|ing)?|runs?|running|steps?)\b/i, 'Footsteps', 'Match the pace, surface, and distance in the description.'],
      [/\bdoors?\b/i, 'Door movement', 'Play the described door action, with the timing and distance it calls for.'],
      [/\b(?:cars?|trains?|buses?|driv(?:e|es|ing))\b/i, 'Vehicle movement', 'Focus on the movement of the vehicle in the description.'],
      [/\b(?:pour(?:s|ing)?|cups?|glasses?)\b/i, 'Pouring and handling', 'Focus on the liquid and objects described in the scene.'],
    ].find(([pattern])=>pattern.test(scene));
    const instruments=['violin','viola','cello','piano','guitar','flute','synthesizer'].filter(instrument=>new RegExp(`\\b${instrument}\\b`,'i').test(scene));
    const musicName=instruments.length
      ? `${moodLabel==='Neutral'?'Instrumental':moodLabel} score · ${instruments.join(', ')}`
      : moodLabel==='Neutral'?'Instrumental score':moodLabel+' score';
    const musicNotes=requested.includes('Music')
      ? 'Follow the requested instrumentation, emotional progression, timing, and exclusions.'
      : 'Shape an instrumental score to the pacing and feeling described for the scene.';
    const layers = [
      {name:ambience?.[1] || 'Background sound', notes:ambience?.[2] || 'Build a continuous background from the setting and audible details in the description.', category:'Ambience', level:1},
      {name:action?.[1] || 'Foreground sound', notes:action?.[2] || 'Focus on the most audible action described in the scene.', category:'Action & Foley', level:1},
      {name:musicName, notes:musicNotes, category:'Music', level:energy>0?1:0},
    ];
    return layers.map(layer=>({
      id:unique('suggestion'),
      ...layer,
      checked:!excluded.includes(layer.category) && (!requested.length || requested.includes(layer.category)),
      recommended:layer.category===requested[0],
      excluded:excluded.includes(layer.category),
      request:{...layer,scene,duration,tone,energy,customMood,mood:moodLabel,prompt:buildPrompt(layer,direction)},
    }));
  }
  function suggestMood(text){return serverMoods.get(text)||(/chase|urgent|run|panic/.test(text.toLowerCase())?[-76,70]:/calm|peaceful|gentle|sunny/.test(text.toLowerCase())?[65,-60]:/joy|happy|celebrat/.test(text.toLowerCase())?[70,65]:/night|rain|dark|uneasy/.test(text.toLowerCase())?[-65,-32]:[0,0]);}
  function sceneMood(scene){
    const stated=window.SceneSoundDirection.statedMood(scene);
    const [tone,energy]=stated?.point || suggestMood(scene);
    return {tone,energy,moodLabel:stated?.label || ''};
  }
  function requestMood(scene){if(serverConfig.connected)window.SceneSoundBridge.send('mood',{scene,revision:moodRevision});}
  function binForMood(label){
    const category={Peaceful:'Calm',Uneasy:'Tense'}[label] || label;
    const name=state.binAliases[category] || category;
    return state.bins.includes(name)?name:state.binAliases.Other || state.bins[0];
  }
  function binOptions(selectedBin){
    return state.bins.map(bin=>`<option value="${esc(bin)}" ${bin===selectedBin?'selected':''}>${esc(bin)}</option>`).join('');
  }
  function moveTakeToBin(take,bin){
    if(!take || !state.bins.includes(bin) || take.bin===bin)return;
    if(state.bin===take.bin)state.bin=bin;
    take.bin=bin;
    renderLibrary();
    renderTakes();
    persist();
    notice(`Moved ${take.name} to ${bin}.`);
  }
  function openRenameBin(name){if(name==='all'||!state.bins.includes(name))return;renamingBin=name;$('rename-bin-name').value=name;$('rename-bin-error').hidden=true;openDialog('rename-bin-dialog');$('rename-bin-name').focus();$('rename-bin-name').select();}
  function renameBin(oldName,newName){
    const name=newName.trim();if(!name||name.length>32||name.toLowerCase()==='all'||state.bins.some(b=>b!==oldName&&b.toLowerCase()===name.toLowerCase()))throw new Error('Choose a unique bin name of 1–32 characters.');
    const index=state.bins.indexOf(oldName);if(index<0)throw new Error('This bin no longer exists.');
    state.bins[index]=name;for(const a of state.assets)if(a.bin===oldName)a.bin=name;
    for(const key of Object.keys(state.binAliases))if(state.binAliases[key]===oldName)state.binAliases[key]=name;
    state.binAliases[oldName]=name;if(state.bin===oldName)state.bin=name;renderLibrary();renderTakes();persist();
    return name;
  }
  function showStage(next){
    if(openingProject)return;
    if(next==='suggestions'&&!suggestions.length)return;
    if(next==='editor'&&!state.hasProject)return;
    if(next!=='suggestions')$('suggestion-cards').querySelectorAll('audio').forEach(player=>player.pause());
    stopPlayback(false);if(next!=='upload'&&!$('intake-video').paused)$('intake-video').pause();stage=next;
    for(const name of ['upload','suggestions','editor'])$(name+'-screen').hidden=name!==next;
    const order=['upload','suggestions','editor'];
    document.querySelectorAll('[data-stage]').forEach(b=>{b.classList.toggle('active',b.dataset.stage===next);b.classList.toggle('complete',order.indexOf(b.dataset.stage)<order.indexOf(next));b.disabled=b.dataset.stage==='suggestions'?!suggestions.length:b.dataset.stage==='editor'?!state.hasProject:false;});
    if(next==='editor')renderEditor();
    if(next==='suggestions')renderSuggestions();
    window.scrollTo({top:0,behavior:'instant'});
  }
  function renderIntake(){
    const ready=!!videoURL||intakeSample;
    $('upload-empty').hidden=ready;$('intake-video').hidden=!videoURL;$('intake-sample').hidden=!intakeSample||!!videoURL;
    $('replace-video').hidden=!ready;
    $('intake-file-name').textContent=videoURL?`${file.name} · ${intakeDuration.toFixed(1)}s`:intakeSample?'Sample storyboard · 12.0s':state.hasProject&&!state.sample?'Saved footage is not attached; choose it again for video preview.':'No video selected';
  }
  async function loadVideo(newFile){
    $('intake-error').hidden=true;
    if(!newFile||!(/\.mp4$/i.test(newFile.name)||newFile.type==='video/mp4')){notice('Choose an MP4 video.');return;}
    if(newFile.size>25*1024*1024){notice('Choose an MP4 under 25 MB, matching Annie’s upload limit.');return;}
    const url=URL.createObjectURL(newFile),probe=document.createElement('video');probe.preload='metadata';probe.src=url;
    const length=await new Promise(resolve=>{const timeout=setTimeout(()=>resolve(null),10000);probe.onloadedmetadata=()=>{clearTimeout(timeout);resolve(Number.isFinite(probe.duration)&&probe.duration>0?probe.duration:null);};probe.onerror=()=>{clearTimeout(timeout);resolve(null);};});
    if(!length){URL.revokeObjectURL(url);notice('This video could not be read. Choose another playable MP4.');return;}
    stopPlayback(false);if(videoURL)URL.revokeObjectURL(videoURL);videoURL=url;file=newFile;intakeSample=false;intakeDuration=length;
    const originalFileId=newFile.name+':'+newFile.size+':'+newFile.lastModified;
    if(state.originalFileId!==originalFileId)state.original=originalDefaults();
    state.originalFileId=originalFileId;originalBuffer=null;originalMono=null;originalVersion++;
    $('intake-file-name').textContent='Reading original audio locally…';
    try{originalBuffer=await window.SceneSoundMedia.decodeOriginal(newFile);}catch(_){originalBuffer=null;}
    $('intake-video').src=url;$('scene-video').src=url;
    if(state.hasProject){state.sample=false;state.fileName=file.name;state.mediaDuration=length;persistSoon();}
    renderIntake();if(stage==='editor')renderEditor();
    notice(originalBuffer?'Footage and original audio loaded. Original audio starts enabled.':'Footage loaded. No usable original audio was detected in this MP4.');
  }
  const pendingSuggestion=()=>suggestions.find(layer=>layer.busy || layer.job);

  function renderPreviewSource(){
    const source=$('suggest-source');
    const live=serverConfig.connected && serverConfig.configured;
    source.options[1].disabled=!live;
    source.value=live?preferredPreviewSource:'demo';
    $('suggest-source-note').textContent=source.value==='stable'
      ? 'Suggest audio layers generates one preview for the requested sound type and uses API credits.'
      : live?'Review the suggestions without spending credits.':'Review suggestions for free. Add a key in Generation setup to generate audio.';
  }

  function prepareSuggestions(useStable){
    const scene=$('intake-description').value.trim();
    if ((!videoURL&&!intakeSample) || !scene) {
      $('intake-error').textContent=scene?'Upload a video first, or try the sample scene.':'Add a short description of the scene.';
      $('intake-error').hidden=false;
      return;
    }
    $('intake-error').hidden=true;
    const duration=Number($('intake-duration').value);
    const media=videoURL || intakeSample;
    const sameDraft=suggestionDraft?.scene===scene && suggestionDraft.duration===duration && suggestionDraft.media===media;
    if (!sameDraft && pendingSuggestion()) {
      showStage('suggestions');
      notice('Finish or dismiss the current preview before starting a different scene.');
      return;
    }
    if (!sameDraft) {
      for (const layer of suggestions) if (layer.preview) URL.revokeObjectURL(layer.preview.url);
      suggestionDraft={scene,duration,...sceneMood(scene),customMood:'',media};
      suggestions=suggestionsFor(suggestionDraft);
      // The footage stays in the browser. Only the prompt and duration go to Stable Audio.
      requestMood(scene);
      $('suggested-description').textContent=scene;
      $('suggested-file').textContent=videoURL?file.name:'Sample storyboard';
      $('suggested-duration').textContent=duration+'s requested';
      $('suggested-mood').textContent='Suggested mood: '+labelForMood(suggestionDraft);
      buildSuggestionCards();
    }
    suggestionDraft.mode=useStable?'stable':'demo';
    renderSuggestions();
    showStage('suggestions');
    const first=suggestions.find(layer=>layer.checked && layer.recommended) || suggestions.find(layer=>layer.checked);
    if (useStable && first && !first.preview && !first.error && !first.job) generateSuggestion(first);
  }

  function buildSuggestionCards(){
    $('suggestion-cards').innerHTML=suggestions.map(layer=>`
      <article class="suggestion-card" id="${layer.id}">
        <h2>${esc(layer.category)}</h2>
        <h3>${esc(layer.name)}</h3>
        <p>${esc(layer.notes)}</p>
        ${layer.recommended?'<span class="suggestion-type">Requested in your description</span>':''}
        <label><input type="checkbox" data-suggestion="${layer.id}" ${layer.checked?'checked':''}> Include layer<span class="sr-only">: ${esc(layer.category)}</span></label>
        <div class="suggestion-preview">
          <details><summary>View audio prompt</summary><pre>${esc(layer.request.prompt)}</pre></details>
          <p class="help" data-preview-status role="status"></p>
          <p class="form-error" data-preview-error role="alert" hidden></p>
          <audio controls preload="metadata" aria-label="${esc(layer.name)} preview" hidden></audio>
          <div class="suggestion-preview-actions">
            <button class="button compact" data-preview-action="generate">Generate with Stable Audio</button>
            <button class="button compact" data-preview-action="check" hidden>Check status</button>
            <button class="text-button" data-preview-action="forget" hidden>Dismiss preview</button>
          </div>
        </div>
      </article>`).join('');
  }

  function renderSuggestions(){
    const pending=pendingSuggestion();
    const live=serverConfig.connected && serverConfig.configured;
    $('suggestion-status').textContent=suggestionDraft.mode==='demo'
      ? 'Suggestions only. Previewing these prompts uses no API credits.'
      : 'Each generated layer uses credits. Check status retrieves your existing request.';
    for (const layer of suggestions) {
      const card=$(layer.id);
      card.classList.toggle('selected',layer.checked);
      const player=card.querySelector('audio');
      player.hidden=!layer.preview;
      if (layer.preview && player.getAttribute('src')!==layer.preview.url) player.src=layer.preview.url;
      const generate=card.querySelector('[data-preview-action="generate"]');
      generate.hidden=Boolean(layer.job || layer.preview);
      generate.disabled=!live || !layer.checked || Boolean(pending) || openingProject;
      for (const action of ['check','forget']) {
        const button=card.querySelector(`[data-preview-action="${action}"]`);
        button.hidden=!layer.job;
        button.disabled=Boolean(layer.busy) || (action==='check' && !live);
      }
      const status=layer.busy || (layer.preview?'Stable Audio preview ready.':layer.job?'Stable Audio accepted the request. Waiting for audio…':layer.checked?'Prompt ready':layer.excluded?'Excluded by your description':'Optional layer');
      card.querySelector('[data-preview-status]').textContent=status;
      const error=card.querySelector('[data-preview-error]');
      error.textContent=layer.error || '';
      error.hidden=!layer.error;
    }
    const count=suggestions.filter(layer=>layer.checked).length;
    $('selected-layer-count').textContent=count+' layer'+(count===1?'':'s')+' selected';
    $('open-editor').disabled=!count || Boolean(pending) || openingProject;
  }

  function generateSuggestion(layer){
    if (!serverConfig.configured || !layer.checked || pendingSuggestion() || layer.preview || openingProject) return;
    delete layer.error;
    layer.busy='Sending the scene prompt to Stable Audio…';
    layer.autoChecks=5;
    window.SceneSoundBridge.send('generate',{track_id:layer.id,request:layer.request});
    renderSuggestions();
  }

  function checkSuggestion(layer){
    if (!layer.job || layer.busy || !serverConfig.configured) return;
    clearTimeout(layer.timer);
    delete layer.error;
    layer.busy='Checking Stable Audio status…';
    window.SceneSoundBridge.send('check',{track_id:layer.id,...layer.job});
    renderSuggestions();
  }

  async function handleSuggestionResponse(layer,response){
    delete layer.busy;
    if (response.status==='pending') {
      layer.job={generation_id:response.generation_id,request:response.request};
      if (layer.autoChecks>0) {
        layer.timer=setTimeout(()=>{
          if (stage!=='suggestions') return;
          layer.autoChecks--;
          checkSuggestion(layer);
        },6000);
      }
    } else if (response.status==='audio') {
      layer.busy='Preparing audio playback…';
      renderSuggestions();
      try {
        const decoded=await decodeProviderAudio(response);
        layer.preview={response,decoded,url:URL.createObjectURL(decoded.blob)};
        delete layer.job;
      } catch (_) {
        layer.error='This audio could not be decoded. Check status to retrieve the same result again.';
      }
      delete layer.busy;
    } else if (response.status==='error') {
      layer.error=response.message;
    } else if (response.status==='forgotten') {
      delete layer.job;
      delete layer.error;
    }
    renderSuggestions();
  }
  async function startProject(){
    if (openingProject || pendingSuggestion()) return;
    if (suggestionDraft.media!==(videoURL || intakeSample)) {
      showStage('upload');
      notice('Suggest audio layers again for the attached footage.');
      return;
    }
    openingProject=true;
    renderSuggestions();
    stopPlayback(true);
    $('suggestion-cards').querySelectorAll('audio').forEach(player=>player.pause());
    const {scene,duration,tone,energy,moodLabel}=suggestionDraft;
    const picked=suggestions.filter(layer=>layer.checked);
    state={...defaults(),hasProject:true,scene,duration,sample:intakeSample,fileName:videoURL?file.name:'Sample storyboard',mediaDuration:videoURL?intakeDuration:12};
    state.original=originalDefaults();state.originalFileId=file?file.name+':'+file.size+':'+file.lastModified:null;
    state.binAliases={};
    state.mode=picked.some(layer=>layer.preview)?'stable':suggestionDraft.mode;
    [state.tone,state.energy]=[tone,energy];
    state.moodLabel=moodLabel;
    let firstGeneratedTrack, allAudioStored=true;
    for(const [index,s] of picked.entries()){
      const t={id:unique('track'),name:s.name,category:s.category,notes:s.notes,level:s.level,volume:s.category==='Music'?35:s.category==='Ambience'?50:80,mute:false,solo:false};t.prompt=buildPrompt(t);t.signature=context(t);t.manual=false;
      state.tracks.push(t);
      if (s.preview) {
        const {response,decoded}=s.preview;
        t.prompt=response.request.prompt;
        const {stored}=await storeProviderTake(t,response,decoded);
        allAudioStored=allAudioStored && stored;
        firstGeneratedTrack ??= t;
        continue;
      }
      for(let n=0;n<3;n++){
        const variant={...t,level:n};const snap={...snapshot(variant),prompt:buildPrompt(variant)};
        const a={id:unique('take'),trackId:t.id,category:t.category,trackName:t.name,name:t.name+' · '+['soft','balanced','driven'][n],take:n+1,duration,level:n,seed:459+index*127+n*31,bin:binForMood(snap.mood),snapshot:snap,source:'Synthetic demo'};
        state.assets.push(a);if(n===(t.category==='Music'?0:1))t.activeTake=a.id;
      }
    }
    state.selected=(firstGeneratedTrack || state.tracks[Math.min(1,state.tracks.length-1)]).id;
    state.browsed=selected().activeTake;
    if(firstGeneratedTrack) state.inspector='takes';
    else if(duration>8)state.edits[selected().activeTake]={start:1.4,end:round(duration-1.3),fadeIn:.2,fadeOut:.4};
    openingProject=false;
    renderSuggestions();
    persist();showStage('editor');
    if (!allAudioStored) notice('Browser storage could not save all audio. Export your mix before closing this page.');
  }

  function sourceSamples(a){
    if(a.binaryKey){
      const buffer=providerBuffers.get(a.id);if(!buffer)return new Float32Array(Math.ceil(a.duration*RATE));
      const cacheKey=a.id+'-decoded';if(sampleCache.has(cacheKey))return sampleCache.get(cacheKey);
      const samples=new Float32Array(Math.ceil(buffer.duration*RATE)),channels=Array.from({length:buffer.numberOfChannels},(_,i)=>buffer.getChannelData(i));
      for(let i=0;i<samples.length;i++){const at=Math.min(buffer.length-1,Math.floor(i/RATE*buffer.sampleRate));for(const channel of channels)samples[i]+=channel[at]/channels.length;}
      sampleCache.set(cacheKey,samples);return samples;
    }
    if(a.original){
      if(!originalBuffer)return new Float32Array(Math.round(a.duration*RATE));
      if(!originalMono){originalMono=new Float32Array(Math.ceil(originalBuffer.duration*RATE));const channels=Array.from({length:originalBuffer.numberOfChannels},(_,i)=>originalBuffer.getChannelData(i));for(let i=0;i<originalMono.length;i++){const at=Math.min(originalBuffer.length-1,Math.floor(i/RATE*originalBuffer.sampleRate));for(const c of channels)originalMono[i]+=c[at]/channels.length;}}
      return originalMono;
    }
    if(sampleCache.has(a.id))return sampleCache.get(a.id);
    const result=new Float32Array(Math.round(a.duration*RATE)),history=new Float32Array(6);let seed=a.seed>>>0,moving=0;
    const random=()=>{seed+=0x6D2B79F5;let n=seed;n=Math.imul(n^(n>>>15),n|1);n^=n+Math.imul(n^(n>>>7),n|61);return (((n^(n>>>14))>>>0)/4294967296)*2-1;};
    for(let i=0;i<result.length;i++){
      const t=i/RATE,n=random();let v;
      if(a.category==='Ambience'){moving+=n-history[i%6];history[i%6]=n;v=moving/6*(.15+a.level*.04)*(.85+.15*Math.sin(2*Math.PI*.37*t));}
      else if(a.category==='Action & Foley'){const b=t%[1.15,.72,.39][a.level];v=Math.exp(-b*24)*(.38*Math.sin(2*Math.PI*83*b)+.12*n);}
      else{const b=t%[2,1,.5][a.level];v=.16*Math.exp(-b*2)*(Math.sin(2*Math.PI*220*t)+.4*Math.sin(2*Math.PI*330*t));}
      result[i]=clamp(v*Math.min(1,t*80)*Math.min(1,(a.duration-t)*80),-1,1);
    }sampleCache.set(a.id,result);return result;
  }
  function editedSamples(t,volume=true){
    const a=active(t),e=editFor(a),samples=sourceSamples(a).slice(Math.round(e.start*RATE),Math.round(e.end*RATE)),ni=Math.min(samples.length,Math.round(e.fadeIn*RATE)),no=Math.min(samples.length,Math.round(e.fadeOut*RATE));
    for(let i=0;i<samples.length;i++){let g=volume?t.volume/100:1;if(ni>0&&i<ni)g*=ni===1?0:i/(ni-1);if(no>0&&i>=samples.length-no)g*=no===1?0:(samples.length-1-i)/(no-1);samples[i]*=g;}return samples;
  }
  function wavBytes(samples){
    const bytes=new ArrayBuffer(44+samples.length*2),v=new DataView(bytes),word=(at,s)=>{for(let i=0;i<s.length;i++)v.setUint8(at+i,s.charCodeAt(i));};
    word(0,'RIFF');v.setUint32(4,36+samples.length*2,true);word(8,'WAVE');word(12,'fmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);v.setUint32(24,RATE,true);v.setUint32(28,RATE*2,true);v.setUint16(32,2,true);v.setUint16(34,16,true);word(36,'data');v.setUint32(40,samples.length*2,true);samples.forEach((s,i)=>v.setInt16(44+i*2,clamp(s,-1,1)*32767,true));return bytes;
  }
  function wave(a,e,cropped=false){
    const cache=a.id+'-'+(cropped?e.start+'-'+e.end:'full'),count=80;
    let values=peakCache.get(cache);
    if(!values){const samples=sourceSamples(a),start=cropped?Math.round(e.start*RATE):0,end=cropped?Math.round(e.end*RATE):samples.length;values=[];for(let i=0;i<count;i++){let p=0;for(let j=Math.floor(start+i*(end-start)/count);j<Math.floor(start+(i+1)*(end-start)/count);j++)p=Math.max(p,Math.abs(samples[j]));values.push(p);}const max=Math.max(.01,...values);values=values.map(v=>v/max);peakCache.set(cache,values);}
    const bars=values.map((v,i)=>{const time=(i+.5)*a.duration/count,kept=cropped||time>=e.start&&time<=e.end,h=4+v*72;return `<rect x="${i*1000/count+2}" y="${(100-h)/2}" width="7" height="${h}" rx="1" fill="${kept?'#c5b3df':'#5d546a'}"/>`;}).join('');
    return `<svg viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">${!cropped?`<rect x="${e.start/a.duration*1000}" width="${(e.end-e.start)/a.duration*1000}" height="100" fill="#5c457a55"/>`:''}${bars}</svg>`;
  }
  function renderLibrary(preserveBins=false){
    if(!preserveBins)$('bins').innerHTML=['all',...state.bins].map(b=>`<div class="bin-item"><button class="bin-button ${state.bin===b?'active':''}" data-bin="${esc(b)}" aria-pressed="${state.bin===b}"><span aria-hidden="true">▱</span><span class="bin-name-label">${b==='all'?'All moods':esc(b)}</span><span class="bin-count">${b==='all'?state.assets.length:state.assets.filter(a=>a.bin===b).length}</span></button>${b==='all'?'':`<button class="rename-bin-button" data-rename="${esc(b)}" aria-label="Rename ${esc(b)} mood bin" title="Rename bin (or double-click its name)">✎</button>`}</div>`).join('');
    document.querySelectorAll('#bins [data-bin]').forEach(button=>{const active=button.dataset.bin===state.bin;button.classList.toggle('active',active);button.setAttribute('aria-pressed',active);});
    const requests=[...new Set(state.assets.map(a=>a.snapshot.scene))];
    $('request-filter').innerHTML='<option value="all">All requests</option>'+requests.map(s=>`<option value="${esc(s)}" ${state.request===s?'selected':''}>${esc(s.length>42?s.slice(0,39)+'…':s)}</option>`).join('');
    const assets=state.assets.filter(a=>(state.bin==='all'||a.bin===state.bin)&&(state.request==='all'||a.snapshot.scene===state.request));
    $('asset-count').textContent=assets.length;
    $('asset-list').innerHTML=assets.map(a=>{
      const used=trackById(a.trackId)?.activeTake===a.id;
      return `<article class="asset-card ${state.browsed===a.id?'browsed':''}">
        <div class="asset-card-top"><button data-browse="${esc(a.id)}">${esc(a.name)}</button></div>
        <small>Take ${String(a.take).padStart(2,'0')} · ${a.duration.toFixed(1)}s · ${esc(a.bin)} · ${a.source==='Stable Audio'?'Stable Audio':'Demo'}</small>
        <div class="asset-wave">${wave(a,editFor(a),true)}</div>
        <button class="text-button" data-use="${esc(a.id)}" ${used?'disabled':''}>${used?'✓ In mix':'Use in mix →'}</button>
        <label class="asset-bin-control">Move to mood bin<span class="sr-only">: ${esc(a.name)}</span>
          <select data-file-take="${esc(a.id)}">${binOptions(a.bin)}</select>
        </label>
      </article>`;
    }).join('')||'<p class="empty-library">No takes here yet. Choose All moods to find a take to move.</p>';
    $('library-panel').hidden=state.leftTab!=='library';$('scene-panel').hidden=state.leftTab!=='scene';
    $('library-tab').classList.toggle('active',state.leftTab==='library');$('scene-tab').classList.toggle('active',state.leftTab==='scene');$('library-tab').setAttribute('aria-pressed',state.leftTab==='library');$('scene-tab').setAttribute('aria-pressed',state.leftTab==='scene');
  }
  function renderMood(){
    $('scene-description').value=state.scene;$('custom-mood').value=state.customMood;$('duration').value=state.duration;$('duration-value').textContent=state.duration+'s';
    $('tone').value=state.tone;$('energy').value=state.energy;$('tone-value').textContent=signed(state.tone);$('energy-value').textContent=signed(state.energy);$('mood-label').textContent=mood();$('mood-point').style.left=(50+state.tone/2)+'%';$('mood-point').style.top=(50-state.energy/2)+'%';
  }
  function originalTimeline(length){
    const t=state.original,ready=!!originalBuffer,duration=originalBuffer?.duration||state.mediaDuration||12;
    const label=ready?'Source from footage':state.sample?'Storyboard has no source audio':videoURL?'No decodable source audio':'Reattach original footage';
    const a={id:'original-source-'+originalVersion,original:true,duration},e={start:0,end:duration};
    $('original-audio-status').textContent=ready?(audible(t)?'Original audio · on':t.mute?'Original audio · muted':'Original audio · silenced by solo'):label;
    return `<div class="timeline-row original-audio-row" data-track="${ORIGINAL}" data-category="Original audio"><div class="timeline-track-label audio-track-label"><div class="track-select"><strong>Original audio</strong><small>${esc(label)}</small></div><button class="mix-toggle" data-mute="${ORIGINAL}" aria-label="Mute original audio" title="Mute original audio" aria-pressed="${t.mute}" ${ready?'':'disabled'}>M</button><button class="mix-toggle" data-solo="${ORIGINAL}" aria-label="Solo original audio" title="Solo: hear only original audio" aria-pressed="${t.solo}" ${ready?'':'disabled'}>S</button><label class="track-gain"><span class="sr-only">Original audio volume</span><input type="range" min="0" max="100" value="${t.volume}" data-volume="${ORIGINAL}" ${ready?'':'disabled'}><output id="gain-${ORIGINAL}">${t.volume}%</output></label></div><div class="timeline-lane"><div class="audio-clip original-source-clip ${ready&&audible(t)?'':'muted'}" style="left:0;width:${Math.min(100,duration/length*100)}%"><span class="clip-name">${ready?'Original audio · '+duration.toFixed(1)+'s':esc(label)}</span>${ready?wave(a,e,true):'<span class="silent-source-line"></span>'}</div></div></div>`;
  }
  function renderTimeline(){
    const length=total();$('ruler').innerHTML=Array.from({length:7},(_,i)=>`<span style="left:${i/6*100}%">${clock(i/6*length)}</span>`).join('');
    $('video-timeline-clip').style.width=(state.mediaDuration||12)/length*100+'%';$('video-timeline-clip').style.right='auto';$('timeline-file-name').textContent=state.fileName||'Sample storyboard';$('timeline-video-duration').textContent=(state.mediaDuration||12).toFixed(1)+'s · video';
    const anySolo=playableTracks().some(t=>t.solo);
    $('timeline-tracks').innerHTML=state.tracks.map(t=>{const a=active(t),e=editFor(a),audible=!t.mute&&(!anySolo||t.solo),span=e.end-e.start;return `<div class="timeline-row ${t.id===state.selected?'selected':''}" data-track="${esc(t.id)}" data-category="${esc(t.category)}"><div class="timeline-track-label audio-track-label"><button class="track-select" data-select="${esc(t.id)}"><strong>${esc(t.name)}</strong><small>${esc(t.category)}</small></button><button class="mix-toggle" data-mute="${esc(t.id)}" aria-label="Mute ${esc(t.name)}" aria-pressed="${t.mute}">M</button><button class="mix-toggle" data-solo="${esc(t.id)}" aria-label="Solo ${esc(t.name)}" aria-pressed="${t.solo}">S</button><label class="track-gain"><span class="sr-only">${esc(t.name)} volume</span><input type="range" min="0" max="100" value="${t.volume}" data-volume="${esc(t.id)}"><output id="gain-${esc(t.id)}">${t.volume}%</output></label></div><div class="timeline-lane"><button type="button" class="audio-clip ${t.id===state.selected?'selected':''} ${!audible?'muted':''}" data-clip="${esc(t.id)}" aria-label="Edit ${esc(t.name)}, take ${a.take}" style="left:${e.start/length*100}%;width:${span/length*100}%"><span class="clip-name">${esc(t.name)} · Take ${String(a.take).padStart(2,'0')} · ${span.toFixed(1)}s</span>${wave(a,e,true)}<span class="fade-wedge in" style="width:${e.fadeIn/span*100}%"></span><span class="fade-wedge out" style="width:${e.fadeOut/span*100}%"></span><span class="trim-handle start" data-trim="start" title="Drag in point"></span><span class="trim-handle end" data-trim="end" title="Drag out point"></span></button></div></div>`;}).join('');
    $('timeline-tracks').insertAdjacentHTML('afterbegin',originalTimeline(length));
    $('track-status').textContent='Original audio + '+state.tracks.length+' layer'+(state.tracks.length===1?'':'s');$('seek').max=length;updatePlayhead();
  }
  function renderClip(){
    const t=selected();if(!t)return;const a=active(t),e=editFor(a),span=e.end-e.start;
    $('clip-waveform').innerHTML=wave(a,e);$('trim-summary').textContent=`${e.start.toFixed(1)}s → ${e.end.toFixed(1)}s · ${span.toFixed(1)}s kept`;
    $('trim-in').value=e.start.toFixed(1);$('trim-in').max=(e.end-.1).toFixed(1);$('trim-out').value=e.end.toFixed(1);$('trim-out').max=a.duration;$('trim-out').min=(e.start+.1).toFixed(1);
    for(const side of ['in','out']){const key=side==='in'?'fadeIn':'fadeOut';$('fade-'+side).max=Math.min(2,span).toFixed(1);$('fade-'+side).value=e[key];$('fade-'+side+'-value').textContent=e[key].toFixed(1)+'s';}
  }
  function renderPrompt(){
    const t=selected();if(!t)return;
    $('track-direction').value=t.notes;$('intensity').value=t.level;$('track-prompt').value=t.prompt;$('prompt-edit-label').textContent=t.manual?'· edited by you':'';$('draft-warning').hidden=t.signature===context(t);
  }
  function renderTakes(){
    const t=selected();if(!t)return;const assets=state.assets.filter(a=>a.trackId===t.id).sort((a,b)=>b.take-a.take);
    $('takes-count').textContent=assets.length;$('move-bin').innerHTML=binOptions(active(t)?.bin);
    $('take-history').innerHTML=assets.map(a=>`<article class="take-card ${a.id===t.activeTake?'active':''} ${state.browsed===a.id?'browsed':''}"><h3>Take ${String(a.take).padStart(2,'0')} · ${esc(a.name)}</h3><p>${esc(a.bin)} · ${a.duration.toFixed(1)}s original · ${esc(a.source)}</p><details><summary>Original request & prompt</summary><pre>${esc(a.snapshot.prompt)}\n\n${esc(a.snapshot.scene)}\nMood: ${esc(a.snapshot.mood)} · Intensity: ${a.snapshot.level}</pre></details><button class="button ${a.id!==t.activeTake?'primary':''}" data-use="${esc(a.id)}" ${a.id===t.activeTake?'disabled':''}>${a.id===t.activeTake?'Using in mix':'Use in mix'}</button></article>`).join('');
  }
  function renderInspector(){
    const t=selected(),none=!t;$('track-name').value=t?.name||'No track selected';$('track-name').disabled=none;$('track-category').textContent=t?.category||'Add a layer or restore a library take.';
    $('remove-track').disabled=none||!!t?.job;$('regenerate-track').disabled=none||!!t?.job||(state.mode==='stable'&&(!serverConfig.connected||!serverConfig.configured));$('export-selected').disabled=!state.hasProject;
    document.querySelectorAll('[data-inspector]').forEach(b=>{const on=b.dataset.inspector===state.inspector;b.classList.toggle('active',on);b.setAttribute('aria-selected',on);b.disabled=none;});
    for(const name of ['clip','prompt','takes'])$('inspector-'+name).hidden=none||state.inspector!==name;
    $('pending-job').hidden=!t?.job;$('regenerate-track').textContent=state.mode==='stable'?'↻ Generate Stable Audio take':'↻ Regenerate demo take';
    $('generation-note').textContent=state.mode==='stable'?(serverConfig.configured?'One request for this track; uses API credits. Check status retrieves the result.':'Add your Stability key in Generation setup above the editor.'):'Local synthesized examples demonstrate intensity. Choose Stable Audio for custom prompt-based audio.';
    $('generation-status').textContent=state.mode==='stable'?(serverConfig.configured?'Stable Audio connected to the Python backend. Generate submits your prompt; Check status saves the returned audio as a new take. Existing Demo takes stay labeled.':'Stable Audio needs a server-side key. Open Generation setup above the editor. No request has been sent.'):'DEMO MODE: synthesized examples, no API calls. Choose Stable Audio to generate custom audio from your prompt.';
    $('generation-error').hidden=!t?.lastError;$('generation-error').textContent=t?.lastError||'';
    $('check-job').disabled=!!t?.job&&t.job.status!=='pending';$('forget-job').disabled=!!t?.job&&t.job.status!=='pending';
    if(t){renderClip();renderPrompt();renderTakes();}
  }
  function renderEditor(){
    $('generation-mode').value=state.mode;$('project-name').textContent=state.sample?'After the rain':(state.fileName||'Untitled scene').replace(/\.mp4$/i,'');
    $('viewer-file-name').textContent=state.fileName||'Sample storyboard';$('scene-video').hidden=!videoURL;$('editor-sample').hidden=!!videoURL;
    $('monitor-label').textContent=videoURL?'Local footage · current mix':state.sample?'Sample storyboard · current mix':'Reattach your footage in “Your scene” · demo audio available';
    renderLibrary();renderMood();renderTimeline();renderInspector();
  }
  function selectTrack(id,tab){if(id===ORIGINAL||!trackById(id))return;state.selected=id;state.browsed=trackById(id).activeTake;if(tab)state.inspector=tab;renderTimeline();renderInspector();renderLibrary();persistSoon();}
  function useTake(id){
    const a=assetById(id);if(!a)return;stopPlayback(false);let t=trackById(a.trackId);
    if(!t){t={id:a.trackId,name:a.trackName,category:a.category,notes:a.snapshot.notes,level:a.level,volume:70,mute:false,solo:false,prompt:a.snapshot.prompt,manual:false};t.signature=context(t);state.tracks.push(t);}
    t.activeTake=a.id;state.selected=t.id;state.browsed=id;state.inspector='takes';renderEditor();persist();notice('Take '+a.take+' is in the mix. Your other takes and next-generation prompt are preserved.');
  }
  function finishTake(t,request){
    stopPlayback(false);
    const n=Math.max(0,...state.assets.filter(a=>a.trackId===t.id).map(a=>a.take))+1;
    const a={id:unique('take'),trackId:t.id,category:request.category,trackName:request.name,name:request.name+' · take '+n,take:n,duration:request.duration,level:request.level,seed:459+n*113+state.assets.length*29,bin:binForMood(request.mood),snapshot:clone(request),source:'Synthetic demo'};
    state.assets.push(a);t.activeTake=a.id;state.selected=t.id;state.browsed=a.id;state.inspector='takes';delete t.job;renderEditor();persist();notice('New demo take saved. Earlier takes, prompts, and clip edits are still available.');
  }
  function regenerate(){const t=selected();if(!t||t.job)return;const request=snapshot(t);if(!request.prompt.trim()){notice('Write a generation prompt first.');return;}delete t.lastError;if(state.mode==='stable'){if(!serverConfig.connected||!serverConfig.configured){notice('Configure a Stability API key in Generation setup first.');return;}t.job={request:clone(request),status:'submitting'};window.SceneSoundBridge.send('generate',{track_id:t.id,request});renderInspector();persist();}else finishTake(t,request);}
  async function decodeProviderAudio(response){
    const bytes=Uint8Array.from(atob(response.data),c=>c.charCodeAt(0));
    const blob=new Blob([bytes],{type:response.mime});
    const buffer=await window.SceneSoundMedia.decodeOriginal(blob);
    return {bytes,blob,buffer};
  }
  async function storeProviderTake(t,response,{bytes,buffer}){
    const binaryKey=crypto.randomUUID(),request=response.request;
    let stored=true;try{await window.SceneSoundAudioStore.save(binaryKey,bytes.buffer);}catch(_){stored=false;}
    const n=Math.max(0,...state.assets.filter(a=>a.trackId===t.id).map(a=>a.take))+1;
    const a={id:unique('take'),trackId:t.id,category:request.category,trackName:request.name,name:request.name+' · take '+n,take:n,duration:buffer.duration,level:request.level,bin:binForMood(request.mood),snapshot:clone(request),source:'Stable Audio',binaryKey,generationId:response.generation_id,mime:response.mime};
    providerBuffers.set(a.id,buffer);
    state.assets.push(a);
    t.activeTake=a.id;
    return {asset:a,stored};
  }
  async function finishProviderTake(t,response){
    const {asset,stored}=await storeProviderTake(t,response,await decodeProviderAudio(response));
    stopPlayback(false);state.selected=t.id;state.browsed=asset.id;state.inspector='takes';delete t.job;delete t.lastError;renderEditor();persist();
    notice(stored?'New Stable Audio take saved. Previous takes and prompts are preserved.':'Audio is ready, but browser storage is full. Export this take before closing the page.');
  }
  async function hydrateAudio(){
    await Promise.all(state.assets.filter(a=>a.binaryKey&&!providerBuffers.has(a.id)).map(async a=>{try{const bytes=await window.SceneSoundAudioStore.load(a.binaryKey);if(bytes){const buffer=await window.SceneSoundMedia.decodeOriginal(new Blob([bytes],{type:a.mime||'audio/mpeg'}));providerBuffers.set(a.id,buffer);for(const key of peakCache.keys())if(key.startsWith(a.id+'-'))peakCache.delete(key);}}catch(_){}}));
    if(stage==='editor')renderEditor();
  }
  window.addEventListener('scenesound:config',event=>{
    serverConfig=event.detail;
    renderPreviewSource();
    if(stage==='suggestions')renderSuggestions();
    if(stage==='editor')renderInspector();
  });
  window.addEventListener('scenesound:response',async event=>{
    const response=event.detail;
    if(response.status==='mood'){
      serverMoods.set(response.scene,response.point);
      if(stage==='editor' && response.revision===moodRevision && state.scene===response.scene){
        Object.assign(state,sceneMood(state.scene));
        renderMood();
        directionChanged();
      }
      return;
    }
    const suggestion=suggestions.find(layer=>layer.id===response.track_id);
    if (suggestion) {
      await handleSuggestionResponse(suggestion,response);
      return;
    }
    const t=trackById(response.track_id);if(!t)return;
    if(response.status==='error'){if(response.action==='generate')delete t.job;else if(t.job)t.job.status='pending';t.lastError=response.message;renderInspector();persist();return;}
    if(response.status==='forgotten'){delete t.job;renderInspector();persist();notice('Pending job forgotten. This does not cancel generation at Stability.');return;}
    if(response.status==='pending'){t.job={generation_id:response.generation_id,request:response.request,status:'pending'};delete t.lastError;renderInspector();persist();notice('Generation pending. Check status to retrieve the same job; no new request is submitted.');return;}
    if(response.status==='audio'){
      if(state.assets.some(a=>a.generationId===response.generation_id)){delete t.job;renderInspector();return;}
      try{if(t.job)t.job.status='saving';renderInspector();await finishProviderTake(t,response);}catch(error){t.job={generation_id:response.generation_id,request:response.request,status:'pending'};t.lastError='The returned audio could not be decoded or saved. Check status again; do not submit another generation.';renderInspector();persist();}
    }
  });
  function directionChanged(){const t=selected();if(t)$('draft-warning').hidden=t.signature===context(t);persistSoon();}
  function reviewDraft(){const t=selected();if(!t)return;draftReview={id:t.id,current:t.prompt,next:buildPrompt(t),signature:context(t)};$('current-draft').textContent=draftReview.current;$('replacement-draft').textContent=draftReview.next;openDialog('draft-dialog');}
  function setTrim(id,start,end){
    const t=trackById(id);if(!t)return;const a=active(t),e=editFor(a);e.start=round(clamp(start,0,a.duration-.1));e.end=Math.min(a.duration,round(clamp(end,e.start+.1,a.duration)));e.fadeIn=Math.min(e.fadeIn,e.end-e.start);e.fadeOut=Math.min(e.fadeOut,e.end-e.start);stopPlayback(false);renderTimeline();if(state.selected===id)renderClip();persistSoon();
  }
  function updateExportDialog(){
    const format=$('export-format').value,isVideo=format==='mp4',scope=$('export-scope');
    if(isVideo)scope.value='mix';
    scope.disabled=isVideo||!!exportController;
    scope.querySelector('option[value="clip"]').disabled=isVideo||!selected();
    if(!selected())scope.value='mix';
    let possible=true;
    $('export-description').textContent=isVideo?'MP4 combines your uploaded video with the audible full mix. Mute, solo, and volume are included. It follows the footage’s length and encodes up to 1080p.':scope.value==='clip'?'Exports the selected clip with its trim, fades, and volume. Mute and solo apply to full-mix exports.':`Exports the full audible mix as ${format.toUpperCase()}, including original audio when enabled. Mute, solo, volume, trims, and fades are included.`;
    if(isVideo&&!videoURL){possible=false;$('export-description').textContent='Upload actual MP4 footage first. The sample scene is a storyboard, not a video file.';}
    else if(isVideo&&!window.SceneSoundMedia?.mp4Type()){possible=false;$('export-description').textContent='This browser cannot encode MP4. Use a current Chrome or Safari browser; WAV and MP3 are available here.';}
    $('export-original-note').textContent=originalBuffer?(audible(state.original)?'Original audio: included in the full mix.':'Original audio: excluded by mute or another track’s solo.'):'Original audio is unavailable in this session. Reattach footage with a supported audio stream to include it.';
    $('start-export').disabled=!possible||!!exportController;$('start-export').textContent='Download '+format.toUpperCase();$('export-error').hidden=true;
  }
  function exportBusy(busy){
    $('export-format').disabled=busy;$('export-close').disabled=busy;$('export-progress').hidden=!busy;
    $('cancel-export').textContent=busy?'Cancel export':'Cancel';
    if(busy){$('start-export').disabled=true;$('export-scope').disabled=true;}
    else updateExportDialog();
  }
  function exportProgress(value,label){$('export-meter').value=Math.round(value*100);$('export-progress-label').textContent=label;}
  async function exportAudio(scope,limit,signal){
    const t=selected(),chosen=scope==='clip'?(t?[t]:[]):playableTracks().filter(audible);
    const Context=window.OfflineAudioContext||window.webkitOfflineAudioContext,context=new Context(2,1,44100);
    const entries=chosen.map(track=>({buffer:trackBuffer(track,context),gain:track.volume/100,start:scope==='clip'?0:trackTiming(track).start})).filter(entry=>entry.buffer);
    const duration=scope==='clip'&&t?editFor(active(t)).end-editFor(active(t)).start:limit||total();
    return window.SceneSoundMedia.renderAudio(entries,duration,signal,scope==='mix');
  }
  function downloadBlob(blob,name){const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);}
  async function runExport(){
    if(exportController)return;
    const format=$('export-format').value,scope=format==='mp4'?'mix':$('export-scope').value;
    if(format==='mp4'&&(!videoURL||!window.SceneSoundMedia.mp4Type())){updateExportDialog();return;}
    stopPlayback(false);exportController=new AbortController();const signal=exportController.signal;
    exportBusy(true);$('export-error').hidden=true;exportProgress(.03,'Rendering your audible mix…');
    let error;
    try{
      const buffer=await exportAudio(scope,format==='mp4'?state.mediaDuration:null,signal);
      let blob;
      if(format==='mp3'){exportProgress(.15,'Encoding MP3…');blob=await window.SceneSoundMedia.mp3(buffer,signal,value=>exportProgress(.15+value*.8,'Encoding MP3… '+Math.round(value*100)+'%'));}
      else if(format==='mp4'){exportProgress(.15,'Recording MP4 locally. Keep this tab active…');blob=await window.SceneSoundMedia.mp4(videoURL,buffer,signal,value=>exportProgress(.15+value*.8,'Encoding video… '+Math.round(value*100)+'% — keep this tab active'));}
      else blob=window.SceneSoundMedia.wav(buffer);
      if(signal.aborted)throw new DOMException('Export cancelled.','AbortError');
      const base=(scope==='clip'?selected()?.name:state.fileName.replace(/\.mp4$/i,''))||'scenesound';
      downloadBlob(blob,base.replace(/[^\w -]/g,'_')+'_'+(scope==='clip'?'clip':'mix')+'_preview.'+format);
      exportProgress(1,'Export complete.');closeDialog('export-dialog');notice(format.toUpperCase()+' exported. '+(scope==='clip'?'The clip includes its trim, fades, and volume.':'The full mix includes current mute, solo, volume, trims, and fades.'));
    }catch(caught){if(caught.name==='AbortError')notice('Export cancelled.');else error=caught.message||'Export failed. Try a shorter clip.';}
    finally{exportController=null;exportBusy(false);if(error){$('export-error').textContent=error;$('export-error').hidden=false;}}
  }

  function updatePlayhead(){
    const length=total();head=clamp(head,0,length);$('seek').value=head;$('playback-clock').textContent=clock(head)+' / '+clock(length);
    const inner=document.querySelector('.timeline-inner'),style=getComputedStyle(inner),labels=parseFloat(style.getPropertyValue('--labels'))||176,pad=parseFloat(style.getPropertyValue('--timeline-pad'))||20;
    $('playhead').style.left=(labels+head/length*Math.max(1,inner.clientWidth-labels-pad))+'px';
  }
  function trackBuffer(t,context){
    if(t.id===ORIGINAL)return originalBuffer;
    const a=active(t);
    if(a.binaryKey){const original=providerBuffers.get(a.id);if(!original)throw new Error('This saved audio is unavailable in this browser. Restore it or generate a new take.');const e=editFor(a),start=Math.round(e.start*original.sampleRate),end=Math.min(original.length,Math.round(e.end*original.sampleRate)),buffer=context.createBuffer(original.numberOfChannels,Math.max(1,end-start),original.sampleRate);for(let c=0;c<original.numberOfChannels;c++){const out=buffer.getChannelData(c);out.set(original.getChannelData(c).subarray(start,end));for(let i=0;i<out.length;i++){if(e.fadeIn>0)out[i]*=Math.min(1,i/Math.max(1,e.fadeIn*original.sampleRate-1));if(e.fadeOut>0)out[i]*=Math.min(1,(out.length-1-i)/Math.max(1,e.fadeOut*original.sampleRate-1));}}return buffer;}
    const samples=editedSamples(t,false),buffer=context.createBuffer(1,samples.length,RATE);buffer.getChannelData(0).set(samples);return buffer;
  }
  function trackTiming(t){return t.id===ORIGINAL?{start:0,end:originalBuffer?.duration||0}:editFor(active(t));}
  function updateLevels(){if(!audio)return;for(const [id,n] of sources){const t=trackById(id);if(t)n.gain.gain.setTargetAtTime((mode==='clip'||audible(t))?t.volume/100:0,audio.currentTime,.015);}}
  function stopPlayback(reset=false){
    playTicket++;if(playing&&audio)head=clamp(playOrigin+Math.max(0,audio.currentTime-playStart),0,playEnd||total());playing=false;cancelAnimationFrame(frame);
    for(const n of sources.values()){try{n.source.stop();}catch(_){}n.source.disconnect();n.gain.disconnect();}sources.clear();if(videoURL)$('scene-video').pause();
    if(reset)head=0;$('play-mix').textContent='▶';$('play-mix').setAttribute('aria-label','Play mix');if($('timeline-tracks'))updatePlayhead();if(videoURL&&reset)$('scene-video').currentTime=0;
  }
  async function startPlayback(nextMode='mix'){
    const t=selected();if(nextMode==='clip'&&!t)return;
    stopPlayback(false);mode=nextMode;const ticket=playTicket;
    const Context=window.AudioContext||window.webkitAudioContext;if(!Context){notice('Audio playback is unavailable in this browser.');return;}
    try{
      if(!audio){audio=new Context();master=audio.createDynamicsCompressor();master.connect(audio.destination);}await audio.resume();if(ticket!==playTicket)return;
      if(mode==='clip'){head=editFor(active(t)).start;playEnd=editFor(active(t)).end;}else{if(head>=total()-.03)head=0;playEnd=total();}
      if(videoURL&&mode==='mix'){$('scene-video').currentTime=Math.min(head,$('scene-video').duration||head);if(head<($('scene-video').duration||Infinity))await $('scene-video').play();if(ticket!==playTicket){$('scene-video').pause();return;}}
      playStart=audio.currentTime+.04;playOrigin=head;
      for(const track of mode==='clip'?[t]:playableTracks()){const e=trackTiming(track);if(e.end<=head)continue;const buffer=trackBuffer(track,audio);if(!buffer)continue;const source=audio.createBufferSource(),gain=audio.createGain();source.buffer=buffer;source.connect(gain);gain.connect(master);sources.set(track.id,{source,gain});source.start(playStart+Math.max(0,e.start-head),Math.max(0,head-e.start));}
      playing=true;updateLevels();$('play-mix').textContent='Ⅱ';$('play-mix').setAttribute('aria-label','Pause mix');
      const tick=()=>{if(!playing)return;head=Math.min(playEnd,playOrigin+Math.max(0,audio.currentTime-playStart));updatePlayhead();if(head>=playEnd){stopPlayback(false);return;}frame=requestAnimationFrame(tick);};tick();
    }catch(_){stopPlayback(false);notice('Playback could not start. Press Play again, or choose another MP4.');}
  }

  $('choose-video').addEventListener('click',()=>$('video-upload').click());$('replace-video').addEventListener('click',()=>$('video-upload').click());
  $('video-upload').addEventListener('change',e=>{loadVideo(e.target.files[0]);e.target.value='';});
  const zone=$('drop-zone');zone.addEventListener('dragover',e=>{e.preventDefault();zone.classList.add('dragging');});zone.addEventListener('dragleave',()=>zone.classList.remove('dragging'));zone.addEventListener('drop',e=>{e.preventDefault();zone.classList.remove('dragging');loadVideo(e.dataTransfer.files[0]);});
  $('intake-duration').addEventListener('input',e=>$('intake-duration-value').textContent=e.target.value+' seconds');
  $('sample-scene').addEventListener('click',()=>{
    if(pendingSuggestion()){
      showStage('suggestions');
      notice('Finish or dismiss the current preview before opening the sample scene.');
      return;
    }
    stopPlayback(false);originalBuffer=null;originalMono=null;originalVersion++;
    if(videoURL){URL.revokeObjectURL(videoURL);videoURL=null;file=null;}
    intakeSample=true;intakeDuration=12;
    $('intake-description').value=SAMPLE;
    $('intake-duration').value=12;
    $('intake-duration-value').textContent='12 seconds';
    renderIntake();
    prepareSuggestions(false);
  });
  $('suggest-source').addEventListener('change',event=>{
    preferredPreviewSource=event.target.value;
    renderPreviewSource();
  });
  $('suggest-audio').addEventListener('click',()=>prepareSuggestions($('suggest-source').value==='stable'));
  $('revise-scene').addEventListener('click',()=>showStage('upload'));
  $('suggestion-cards').addEventListener('change',event=>{
    const checkbox=event.target;
    const layer=suggestions.find(item=>item.id===checkbox.dataset.suggestion);
    if(layer) {
      layer.checked=checkbox.checked;
      renderSuggestions();
    }
  });
  $('suggestion-cards').addEventListener('click',event=>{
    const button=event.target.closest('button[data-preview-action]');
    if(!button)return;
    const layer=suggestions.find(item=>item.id===button.closest('.suggestion-card').id);
    if(button.dataset.previewAction==='generate')generateSuggestion(layer);
    if(button.dataset.previewAction==='check')checkSuggestion(layer);
    if(button.dataset.previewAction==='forget' && layer.job && !layer.busy){
      clearTimeout(layer.timer);
      layer.busy='Dismissing the local preview…';
      window.SceneSoundBridge.send('forget',{track_id:layer.id});
      renderSuggestions();
    }
  });
  $('open-editor').addEventListener('click',()=>{if(state.hasProject)openDialog('confirm-dialog');else startProject();});$('confirm-new-project').addEventListener('click',()=>{closeDialog('confirm-dialog');startProject();});
  document.querySelectorAll('[data-stage]').forEach(b=>b.addEventListener('click',()=>showStage(b.dataset.stage)));$('brand-home').addEventListener('click',e=>{e.preventDefault();showStage('upload');});
  $('library-tab').addEventListener('click',()=>{state.leftTab='library';renderLibrary();persistSoon();});$('scene-tab').addEventListener('click',()=>{state.leftTab='scene';renderLibrary();renderMood();persistSoon();});$('edit-scene').addEventListener('click',()=>{state.leftTab='scene';renderLibrary();renderMood();if(innerWidth<700)$('scene-panel').scrollIntoView({behavior:'smooth',block:'start'});});
  $('scene-description').addEventListener('input',e=>{state.scene=e.target.value;directionChanged();});$('custom-mood').addEventListener('input',e=>{state.customMood=e.target.value;directionChanged();});
  for(const field of ['tone','energy'])$(field).addEventListener('input',e=>{state[field]=Number(e.target.value);delete state.moodLabel;moodRevision++;renderMood();directionChanged();});
  $('duration').addEventListener('input',e=>{state.duration=Number(e.target.value);$('duration-value').textContent=state.duration+'s';renderTimeline();directionChanged();});
  $('use-mood-suggestion').addEventListener('click',()=>{Object.assign(state,sceneMood(state.scene));renderMood();directionChanged();requestMood(state.scene);});
  const map=$('mood-map');function moveMood(e){moodRevision++;delete state.moodLabel;const r=map.getBoundingClientRect();state.tone=Math.round(clamp(200*(e.clientX-r.left)/r.width-100,-100,100));state.energy=Math.round(clamp(100-200*(e.clientY-r.top)/r.height,-100,100));renderMood();directionChanged();}
  map.addEventListener('pointerdown',e=>{map.setPointerCapture(e.pointerId);moveMood(e);});map.addEventListener('pointermove',e=>{if(map.hasPointerCapture(e.pointerId))moveMood(e);});map.addEventListener('pointerup',e=>{moveMood(e);map.releasePointerCapture(e.pointerId);persist();});
  $('new-bin').addEventListener('click',()=>{$('bin-form').hidden=!$('bin-form').hidden;if(!$('bin-form').hidden)$('bin-name').focus();});
  $('bin-form').addEventListener('submit',e=>{e.preventDefault();const name=$('bin-name').value.trim();if(!name||name.toLowerCase()==='all'||state.bins.some(b=>b.toLowerCase()===name.toLowerCase())){$('bin-error').textContent='Choose a different bin name.';return;}state.bins.push(name);state.bin=name;$('bin-name').value='';$('bin-error').textContent='';$('bin-form').hidden=true;renderLibrary();renderTakes();persist();});
  $('bins').addEventListener('click',e=>{const rename=e.target.closest('[data-rename]');if(rename){openRenameBin(rename.dataset.rename);return;}const b=e.target.closest('[data-bin]');if(b){state.bin=b.dataset.bin;renderLibrary(true);persistSoon();}});
  $('bins').addEventListener('dblclick',e=>{const b=e.target.closest('[data-bin]');if(b)openRenameBin(b.dataset.bin);});
  $('rename-bin-form').addEventListener('submit',e=>{e.preventDefault();try{const name=renameBin(renamingBin,$('rename-bin-name').value);closeDialog('rename-bin-dialog');notice('Mood bin renamed to '+name+'. Saved takes stayed in the bin.');}catch(error){$('rename-bin-error').textContent=error.message;$('rename-bin-error').hidden=false;}});
  $('request-filter').addEventListener('change',e=>{state.request=e.target.value;renderLibrary();persistSoon();});
  $('asset-list').addEventListener('click',e=>{const use=e.target.closest('[data-use]'),browse=e.target.closest('[data-browse]');if(use)useTake(use.dataset.use);else if(browse){const a=assetById(browse.dataset.browse);state.browsed=a.id;if(trackById(a.trackId)){state.selected=a.trackId;state.inspector='takes';renderTimeline();renderInspector();}renderLibrary();persistSoon();}});
  $('asset-list').addEventListener('change',event=>{
    const id=event.target.dataset.fileTake;
    if(!id)return;
    moveTakeToBin(assetById(id),event.target.value);
    const control=[...$('asset-list').querySelectorAll('[data-file-take]')].find(select=>select.dataset.fileTake===id);
    control?.focus();
  });
  document.querySelectorAll('[data-inspector]').forEach(b=>b.addEventListener('click',()=>{state.inspector=b.dataset.inspector;renderInspector();persistSoon();}));
  $('track-name').addEventListener('input',e=>{const t=selected();if(t){t.name=e.target.value;renderTimeline();directionChanged();}});
  $('track-direction').addEventListener('input',e=>{selected().notes=e.target.value;directionChanged();});$('intensity').addEventListener('change',e=>{selected().level=Number(e.target.value);directionChanged();});
  $('track-prompt').addEventListener('input',e=>{const t=selected();t.prompt=e.target.value;t.manual=true;$('prompt-edit-label').textContent='· edited by you';persistSoon();});
  $('review-draft').addEventListener('click',reviewDraft);$('review-draft-always').addEventListener('click',reviewDraft);
  $('apply-draft').addEventListener('click',()=>{const t=trackById(draftReview?.id);if(!t)return;if(t.prompt!==draftReview.current||context(t)!==draftReview.signature){notice('The prompt or settings changed during review. Open a fresh draft to keep your latest edits.');closeDialog('draft-dialog');return;}t.prompt=draftReview.next;t.signature=draftReview.signature;t.manual=false;closeDialog('draft-dialog');renderPrompt();persist();notice('Reviewed draft applied. Saved takes keep their original prompts.');});
  $('regenerate-track').addEventListener('click',regenerate);$('generation-mode').addEventListener('change',e=>{state.mode=e.target.value;renderInspector();persistSoon();if(state.mode==='stable')notice(serverConfig.configured?'Stable Audio mode: Generate submits one real request for the selected track.':'Add a Stability API key in Generation setup above the editor.');});
  $('check-job').addEventListener('click',()=>{const t=selected();if(t?.job?.generation_id){t.job.status='checking';window.SceneSoundBridge.send('check',{track_id:t.id,generation_id:t.job.generation_id,request:t.job.request});renderInspector();}});$('forget-job').addEventListener('click',()=>{const t=selected();if(t?.job){t.job.status='forgetting';window.SceneSoundBridge.send('forget',{track_id:t.id});renderInspector();}});
  $('take-history').addEventListener('click',e=>{const b=e.target.closest('[data-use]');if(b)useTake(b.dataset.use);});
  $('move-bin').addEventListener('change',event=>moveTakeToBin(active(selected()),event.target.value));
  $('trim-in').addEventListener('input',e=>{const t=selected(),edit=editFor(active(t));setTrim(t.id,Math.min(Number(e.target.value),edit.end-.1),edit.end);});$('trim-out').addEventListener('input',e=>{const t=selected(),edit=editFor(active(t));setTrim(t.id,edit.start,Number(e.target.value));});
  for(const side of ['in','out'])$('fade-'+side).addEventListener('input',e=>{const edit=editFor(active(selected()));edit[side==='in'?'fadeIn':'fadeOut']=clamp(e.target.value,0,edit.end-edit.start);stopPlayback(false);renderClip();renderTimeline();persistSoon();});
  $('reset-clip').addEventListener('click',()=>{if(!selected())return;stopPlayback(false);delete state.edits[active(selected()).id];renderClip();renderTimeline();persist();notice('Clip restored to the original full take.');});
  $('save-clip').addEventListener('click',()=>{persist();notice('Clip edits saved in this browser. Original audio stays intact.');});$('save-project').addEventListener('click',()=>{persist();notice('Project edits saved locally. Reattach your footage after reopening the browser.');});$('export-selected').addEventListener('click',()=>{updateExportDialog();openDialog('export-dialog');});
  $('export-format').addEventListener('change',updateExportDialog);$('export-scope').addEventListener('change',updateExportDialog);$('start-export').addEventListener('click',runExport);
  $('cancel-export').addEventListener('click',()=>{if(exportController)exportController.abort();else closeDialog('export-dialog');});
  $('export-dialog').addEventListener('cancel',event=>{if(exportController){event.preventDefault();exportController.abort();}});
  $('preview-clip').addEventListener('click',()=>startPlayback('clip'));$('play-mix').addEventListener('click',()=>playing&&mode==='mix'?stopPlayback(false):startPlayback('mix'));$('stop-audio').addEventListener('click',()=>stopPlayback(true));$('rewind').addEventListener('click',()=>stopPlayback(true));
  $('seek').addEventListener('input',e=>{const target=Number(e.target.value);stopPlayback(false);head=target;if(videoURL)$('scene-video').currentTime=Math.min(head,$('scene-video').duration||head);updatePlayhead();});
  $('ruler').addEventListener('click',e=>{const r=$('ruler').getBoundingClientRect();stopPlayback(false);head=clamp((e.clientX-r.left)/r.width*total(),0,total());if(videoURL)$('scene-video').currentTime=Math.min(head,$('scene-video').duration||head);updatePlayhead();});
  $('timeline-tracks').addEventListener('click',e=>{const s=e.target.closest('[data-select]'),c=e.target.closest('[data-clip]'),m=e.target.closest('[data-mute]'),solo=e.target.closest('[data-solo]');if(s)selectTrack(s.dataset.select);else if(c&&!e.target.matches('[data-trim]'))selectTrack(c.dataset.clip);if(m){const t=trackById(m.dataset.mute);t.mute=!t.mute;renderTimeline();updateLevels();persistSoon();}if(solo){const t=trackById(solo.dataset.solo);t.solo=!t.solo;renderTimeline();updateLevels();persistSoon();}});
  $('timeline-tracks').addEventListener('input',e=>{if(e.target.matches('[data-volume]')){const t=trackById(e.target.dataset.volume);t.volume=Number(e.target.value);$('gain-'+t.id).textContent=t.volume+'%';updateLevels();persistSoon();}});
  let timelineDrag,inspectorDrag;
  $('timeline-tracks').addEventListener('pointerdown',e=>{const handle=e.target.closest('[data-trim]');if(!handle)return;e.preventDefault();const clip=handle.closest('[data-clip]'),lane=clip.closest('.timeline-lane'),r=lane.getBoundingClientRect();timelineDrag={id:clip.dataset.clip,side:handle.dataset.trim,left:r.left,width:r.width};selectTrack(timelineDrag.id,'clip');$('timeline-tracks').setPointerCapture(e.pointerId);});
  $('timeline-tracks').addEventListener('pointermove',e=>{if(!timelineDrag)return;const t=trackById(timelineDrag.id),a=active(t),edit=editFor(a),time=clamp((e.clientX-timelineDrag.left)/timelineDrag.width*total(),0,a.duration);setTrim(t.id,timelineDrag.side==='start'?Math.min(time,edit.end-.1):edit.start,timelineDrag.side==='end'?time:edit.end);});
  $('timeline-tracks').addEventListener('pointerup',e=>{if(timelineDrag){timelineDrag=null;if($('timeline-tracks').hasPointerCapture(e.pointerId))$('timeline-tracks').releasePointerCapture(e.pointerId);persist();}});
  $('clip-waveform').addEventListener('pointerdown',e=>{if(!selected())return;const r=$('clip-waveform').getBoundingClientRect(),a=active(selected()),edit=editFor(a),time=clamp((e.clientX-r.left)/r.width*a.duration,0,a.duration);inspectorDrag=Math.abs(time-edit.start)<Math.abs(time-edit.end)?'start':'end';$('clip-waveform').setPointerCapture(e.pointerId);setTrim(selected().id,inspectorDrag==='start'?Math.min(time,edit.end-.1):edit.start,inspectorDrag==='end'?time:edit.end);});
  $('clip-waveform').addEventListener('pointermove',e=>{if(!inspectorDrag||!selected())return;const r=$('clip-waveform').getBoundingClientRect(),a=active(selected()),edit=editFor(a),time=clamp((e.clientX-r.left)/r.width*a.duration,0,a.duration);setTrim(selected().id,inspectorDrag==='start'?Math.min(time,edit.end-.1):edit.start,inspectorDrag==='end'?time:edit.end);});
  $('clip-waveform').addEventListener('pointerup',e=>{inspectorDrag=null;if($('clip-waveform').hasPointerCapture(e.pointerId))$('clip-waveform').releasePointerCapture(e.pointerId);persist();});
  $('add-track').addEventListener('click',()=>openDialog('track-dialog'));
  $('create-track').addEventListener('click',()=>{const name=$('new-track-name').value.trim();if(!name){$('new-track-name').focus();return;}const t={id:unique('track'),name,category:$('new-track-category').value,notes:$('new-track-notes').value.trim()||'An isolated '+name.toLowerCase()+' layer.',level:1,volume:65,mute:false,solo:false,manual:false};t.prompt=buildPrompt(t);t.signature=context(t);state.tracks.push(t);closeDialog('track-dialog');$('new-track-name').value='';$('new-track-notes').value='';finishTake(t,snapshot(t));});
  $('remove-track').addEventListener('click',()=>{const t=selected();if(!t||t.job)return;stopPlayback(false);state.tracks=state.tracks.filter(x=>x.id!==t.id);state.selected=state.tracks[0]?.id||null;state.browsed=state.tracks[0]?.activeTake||null;renderEditor();persist();notice('Track removed from the mix. Its saved takes remain in the library.');});
  document.querySelectorAll('[data-close]').forEach(b=>b.addEventListener('click',()=>closeDialog(b.dataset.close)));
  window.addEventListener('resize',updatePlayhead);try{if(window.frameElement)parent.addEventListener('scroll',()=>document.querySelectorAll('dialog[open]').forEach(positionDialog),true);}catch(_){}window.addEventListener('beforeunload',()=>{persist();if(videoURL)URL.revokeObjectURL(videoURL);});
  $('intake-description').value=state.scene;$('intake-duration').value=state.duration;$('intake-duration-value').textContent=state.duration+' seconds';renderIntake();showStage('upload');hydrateAudio();
  window.SceneSoundEditor={getState:()=>clone(state),getOriginalInfo:()=>({ready:!!originalBuffer,duration:originalBuffer?.duration||0,channels:originalBuffer?.numberOfChannels||0}),getAudibleTrackIds:()=>playableTracks().filter(audible).map(t=>t.id),renderExportAudio:(scope,limit)=>exportAudio(scope,limit),getStage:()=>stage,renameBin,selectTrack,useTake,setTrim,regenerate,snapshot,editedSamples:id=>editedSamples(trackById(id)),sourceSamples:id=>sourceSamples(assetById(id)),wavBytes,RATE};
})();
