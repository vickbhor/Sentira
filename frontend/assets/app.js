'use strict';
const $=id=>document.getElementById(id), homeOrb=new Resonance($('homeOrb')), orb=new Resonance($('liveOrb'));
const read=(k,d)=>{try{return JSON.parse(localStorage.getItem('sentira.'+k))??d}catch{return d}}, save=(k,v)=>{try{localStorage.setItem('sentira.'+k,JSON.stringify(v))}catch{}}, el=(tag,text,cls)=>{let n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n};
let liveMeasurement=null, lastSpeechTime=null, lastReplyTime=null, measurementTicket=0;
let finalReport=null, pendingMeasurements=0;
const TOPIC_WORDS=[['School and exams',/\b(?:school|college|exams?|grades?|marks|chemistry|assignments?)\b/i],['Study and presentations',/\b(?:study|studying|presentation|homework|revision)\b/i],['Worry-related words',/\b(?:worry|worried|nervous|anxious|anxiety)\b/i],['Low-mood words',/\b(?:sad|upset|depressed|depression|low mood)\b/i],['Rest and sleep',/\b(?:sleep|sleepy|tired|rest)\b/i],['Family or friends',/\b(?:parents?|family|friends?)\b/i]];
function sessionTopics(){return TOPIC_WORDS.filter(([,pattern])=>history.some(m=>m.role==='user'&&pattern.test(m.content))).map(([name])=>name);}
function textPatterns(){return SentiraTextPatterns.analyze(history);}
function drawTextPatterns(id,data){const n=$(id);n.replaceChildren();const items=SentiraTextPatterns.visibleTopics(data);n.closest('section,article').hidden=!items.length;if(!items.length)return;for(const item of items){const row=el('div',undefined,'topic-score'),head=el('div',undefined,'section-head'),track=el('div',undefined,'bar-track'),bar=el('i');head.append(el('span',item.label),el('strong',item.percent.toFixed(1)+'%'));bar.style.width=item.percent+'%';track.append(bar);row.append(head,track);n.append(row);}}
function sessionMentions(){return SentiraMentions.collect(history);}
function sessionConditions(){return SentiraMentions.conditions(history);}
let history=[], recordings=[], busy=false, recording=null, timer=null, generation=0, models={}, stored=read('history',[]), settings=read('settings',{light:false,speak:false,save:false});
if(!Array.isArray(stored))stored=[];
stored=stored.filter(s=>s&&Array.isArray(s.messages)&&Array.isArray(s.measurements));
let sessionId=newSessionId(), lastCompleted=null;
function newSessionId(){return globalThis.crypto?.randomUUID?.()||Date.now().toString(36)+'-'+Math.random().toString(36).slice(2);}
function persistHistory(){try{localStorage.setItem('sentira.history',JSON.stringify(stored));return true}catch{return false}}
const pages={home:'Overview',live:'Live conversation',audio:'Audio analysis',report:'Session report',classification:'Research classification report',history:'Session history',settings:'Settings',about:'About Sentira',help:'Help & support'};
function route(){let p=location.hash.slice(1);if(!pages[p])p='home';if(p!=='live'&&liveActive){stopLive();requestController?.abort();}document.querySelectorAll('.page').forEach(n=>n.hidden=n.id!==p);document.querySelectorAll('[data-nav]').forEach(n=>n.dataset.nav===p?n.setAttribute('aria-current','page'):n.removeAttribute('aria-current'));$('breadcrumb').textContent=pages[p];if(p==='audio')renderAudio();if(p==='report')renderSummary();if(['live','classification','report'].includes(p))ensureResearchScores();if(p==='history')renderHistory();if(p==='settings'){renderStatus();loadResearch()}window.scrollTo(0,0)}
window.addEventListener('hashchange',route);
function applySettings(){document.body.classList.toggle('light',!!settings.light);$('theme').textContent=settings.light?'Dark theme':'Light theme';$('speak').checked=!!settings.speak;for(const id of ['saveHistory','saveHistoryLive','saveHistoryPage'])$(id).checked=!!settings.save;save('settings',settings)}
$('theme').onclick=()=>{settings.light=!settings.light;applySettings();renderAudio()};$('speak').onchange=e=>{settings.speak=e.target.checked;applySettings()};for(const id of ['saveHistory','saveHistoryLive','saveHistoryPage'])$(id).onchange=e=>{settings.save=e.target.checked;applySettings();renderHistory()};applySettings();
async function api(path,opts){let r=await fetch(path,opts),d;try{d=await r.json()}catch{throw Error('Invalid server response.')}if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:'Request failed. Check your input.');return d}
function status(text,state='idle'){ $('liveState').textContent=text;orb.set(state);homeOrb.set(state) }
function err(id,text){$(id).textContent=text;$(id).classList.toggle('error',!!text&&/unavailable|failed|error|missing|permission|consent/i.test(text))}
function setBusy(on){busy=on;syncControls();}
async function loadStatus(){try{models=await api('/api/status');renderStatus();$('systemStatus').textContent=`Local services: Whisper ${models.whisper_files?'files present':'not installed'} · Qwen ${models.qwen_runtime==='ollama'?(models.qwen_files?'local Ollama available':'local Ollama unavailable'):(models.qwen_files?'files present':'not installed')} · Build ${models.revision||"unknown"} · Text CNN ${models.text_cnn_file?'checkpoint present':'not installed'}. Model files must still pass inference checks.`}catch(e){$('systemStatus').textContent='Local API unavailable.'}}
function renderStatus(){let n=$('modelStatus');n.replaceChildren();for(let [name,ok,loaded] of [['Fine-tuned Whisper Base',models.whisper_files,models.whisper_loaded],['Local Ollama Qwen Instruct',models.qwen_files,false],['Text CNN checkpoint',models.text_cnn_file,false],['Historical audio artifact (hash)',models.historical_audio_artifact,false]]){n.append(el('p',name+' — '+(loaded?'loaded':ok?'available':'not installed')))}n.append(el('p',`Research conversation: ${models.chat_enabled?'enabled':'disabled'}`,'muted'));}

$('refresh').onclick=loadStatus;loadStatus();
function drawMessages(){let n=$('messages');n.replaceChildren();if(!history.length)n.append(el('p','No messages yet. Try a neutral question about books or study routines.','muted'));for(let m of history){let d=el('div',undefined,'message '+m.role);d.append(el('small',m.role==='user'?'You':m.engine==='safety notice'?'Support information':'Sentira'));d.append(el('div',m.content));n.append(d)}n.scrollTop=n.scrollHeight}
const GREETING = 'Hi, I’m Sentira, your AI assistant. Feel free to talk about your day or ask a question.';
let liveActive=false, liveEpoch=0, pendingMic=false, speaking=false, requestController=null, finishSpeech=null;
function openEmergency(cancelRequest=false){stopLive();if(cancelRequest)requestController?.abort();const d=$('emergencyDialog');if(!d.open)d.showModal();$('emergencyClose').focus();}
$('emergencyOpen').onclick=()=>openEmergency(true);
$('emergencyClose').onclick=()=>$('emergencyDialog').close();
$('emergencyDialog').addEventListener('close',()=>{$('emergencyOpen').focus();});
function syncControls(){
  $('send').disabled=busy||speaking;
  $('record').disabled=liveActive||busy||pendingMic||speaking;
  $('stop').disabled=!liveActive;
  $('end').disabled=pendingMeasurements>0||busy||speaking;
  $('end').title=pendingMeasurements>0?'Voice analysis is still running.':busy||speaking?'Wait for the current reply to finish, or stop live mode.':'Finish and view report';
  $('speechFile').disabled=busy||liveActive||speaking;
  $('uploadSpeech').disabled=busy||liveActive||speaking;
}
function greet(){if(!history.length){finalReport=null;history.push({role:'assistant',content:GREETING,engine:'Session welcome'});drawMessages();renderSummary();}}
const preferredVoiceNames=/\b(?:zira|jenny|aria|sonia|libby|hazel|susan|samantha|karen|moira|tessa|veena|female|ava|emma|olivia|natasha|michelle|salli|joanna)\b/i;
function localVoices(){return (window.speechSynthesis?.getVoices()||[]).filter(v=>v.localService&&/^en(?:-|_|$)/i.test(v.lang));}
function preferredVoice(voices=localVoices()){
  return voices.find(v=>v.voiceURI===settings.voiceURI)||voices.find(v=>preferredVoiceNames.test(v.name)&&/natural|neural/i.test(v.name))||voices.find(v=>preferredVoiceNames.test(v.name))||voices.find(v=>v.default)||voices[0];
}
function populateVoices(){const voices=localVoices(),sel=$('voiceChoice');sel.replaceChildren(new Option('Automatic (prefer a female English voice)',''));for(const v of voices)sel.add(new Option(`${v.name} · ${v.lang}`,v.voiceURI));sel.value=voices.some(v=>v.voiceURI===settings.voiceURI)?settings.voiceURI:'';const voice=preferredVoice(voices);$('voiceStatus').textContent=voice?`Current voice: ${voice.name}. Use Preview to hear it.`:'No installed local English voice is currently available.';}
$('voiceChoice').onchange=e=>{settings.voiceURI=e.target.value;save('settings',settings);populateVoices()};
window.speechSynthesis?.addEventListener('voiceschanged',populateVoices);populateVoices();
$('voicePreview').onclick=async()=>{if(liveActive||busy||speaking){$('voiceStatus').textContent='Stop live mode and finish the current reply before previewing.';return;}if(!preferredVoice()){populateVoices();return;}await say('Hello, I’m Sentira. I can help you explore this research workspace.',true);status('Idle');};
async function say(text,force=false){
  if(!force&&!settings.speak)return Promise.resolve();
  if(!window.speechSynthesis){err('voiceMsg','Local voice unavailable. Replies remain visible as text.');return Promise.resolve();}
  let voice=preferredVoice();
  if(!voice&&!speechSynthesis.getVoices().length){await new Promise(resolve=>setTimeout(resolve,600));voice=preferredVoice();}
  if(!voice){err('voiceMsg','No installed local English voice. Check Windows speech settings.');return Promise.resolve();}
  return new Promise(resolve=>{
    let done=false; const u=new SpeechSynthesisUtterance(text); u.voice=voice; u.lang=voice.lang; u.rate=0.96;u.pitch=1;
    const finish=()=>{if(done)return;done=true;clearTimeout(watch);if(finishSpeech===finish)finishSpeech=null;speaking=false;syncControls();resolve()};
    const watch=setTimeout(()=>{speechSynthesis.cancel();finish();},45000);
    u.onstart=()=>status('Speaking','speaking');u.onend=finish;u.onerror=finish;
    finishSpeech=finish;speaking=true;syncControls();try{speechSynthesis.speak(u)}catch{finish()}
  });
}
async function submitTurn(text,fromVoice=false){
  if(busy||speaking||!text.trim())return false;
  if(!$('consent').checked){err('chatError','Consent required.');return false;}
  if(recording)releaseMic();
  greet();let token=generation, epoch=liveEpoch, prior=history.slice(-8).map(({role,content})=>({role,content}));
  const userTurn={role:'user',content:text};history.push(userTurn);drawMessages();renderSummary();$('message').value='';
  setBusy(true);status('Thinking…','thinking');lastReplyTime=null;renderLiveInsights();err('chatError','Generating a reply with local Ollama…');
  const replyStart=performance.now();
  let controller=new AbortController();requestController=controller;
  let watchdog=setTimeout(()=>controller.abort(),180000), ok=false;
  try{
    let d=await api('/api/conversation',{method:'POST',signal:controller.signal,headers:{'Content-Type':'application/json'},body:JSON.stringify({message:text,history:prior,consent:true})});
    if(token!==generation||controller.signal.aborted)return false;
    lastReplyTime=d.engine?.includes('Qwen')?(d.response_seconds??(performance.now()-replyStart)/1000):null;renderLiveInsights();
    history.push({role:'assistant',content:d.reply,engine:d.engine});drawMessages();renderSummary();err('chatError','');ok=true;
    if(d.emergency_required===true){openEmergency();}
    else if(!fromVoice||epoch===liveEpoch)await say(d.reply,liveActive&&epoch===liveEpoch);
  }catch(e){
    if(token===generation){if(history[history.length-1]===userTurn)history.pop();drawMessages();renderSummary();if(!$('message').value)$('message').value=text;err('chatError',e.name==='AbortError'?'Local request stopped or timed out. Retry after checking the server terminal.':e.message);stopLive();}
  }finally{clearTimeout(watchdog);if(requestController===controller)requestController=null;if(token===generation){setBusy(false);status('Idle');}}
  if(ok&&liveActive&&epoch===liveEpoch&&token===generation)await listenNext();return ok;
}
$('chatForm').onsubmit=e=>{e.preventDefault();submitTurn($('message').value.trim())};
$('message').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('chatForm').requestSubmit()}});
$('consent').addEventListener('change',()=>{if(!$('consent').checked){stopLive();requestController?.abort();}else if(location.hash==='#live')greet();});
function clearSession(){generation++;sessionId=newSessionId();finalReport=null;pendingMeasurements=0;stopLive();requestController?.abort();window.speechSynthesis?.cancel();history=[];recordings=[];liveMeasurement=null;lastSpeechTime=null;lastReplyTime=null;measurementTicket++;$('liveMeasureNote').textContent='Speak to see the latest recording measurements.';renderLiveInsights();$('message').value='';$('consent').checked=false;setBusy(false);drawMessages();renderAudio();renderSummary();status('Idle')}
function sessionSnapshot(){return {id:sessionId,date:new Date().toISOString(),messages:history.map(m=>({...m})),measurements:recordings.map(r=>({pitch:r.pitch,loud:r.loud,pause:r.pause,speech:r.speech,duration:r.duration,wordCount:r.wordCount,speechRate:r.speechRate})),topics:sessionTopics(),mentions:sessionMentions(),conditionNames:sessionConditions(),textPatterns:textPatterns()};}
function saveSnapshot(snapshot){if(!snapshot||!snapshot.messages.some(m=>m.role==='user'))return false;const before=stored.slice();stored=[snapshot,...stored.filter(s=>s.id!==snapshot.id)].slice(0,15);if(persistHistory())return true;stored=before;return false;}
$('end').onclick=()=>{if(pendingMeasurements||busy||speaking)return;const snapshot=sessionSnapshot();const finished={date:snapshot.date,measurements:recordings.map(r=>({...r})),user_turn_count:history.filter(m=>m.role==='user').length,topics:sessionTopics(),mentions:sessionMentions(),conditionNames:sessionConditions(),textPatterns:textPatterns()};lastCompleted=snapshot;let saved=null;if(settings.save&&finished.user_turn_count)saved=saveSnapshot(snapshot);clearSession();finalReport=finished;renderSummary();location.hash='report';if(saved!==null)$('historyStatus').textContent=saved?'Completed example saved locally.':'Could not save history in this browser.';};
$('wipe').onclick=()=>{if(!confirm('Delete saved and current session data?'))return;stored=[];const removed=persistHistory();lastCompleted=null;clearSession();renderHistory();$('historyStatus').textContent=removed?'Local history and current session cleared.':'Could not update browser storage.';};
$('clearSaved').onclick=()=>{if(!confirm('Delete all saved conversation history from this browser?'))return;const before=stored;stored=[];if(!persistHistory()){stored=before;$('historyStatus').textContent='Could not delete browser history.';}else $('historyStatus').textContent='Saved history deleted.';renderHistory();};
$('saveSnapshot').onclick=()=>{if(!settings.save){$('historyStatus').textContent='Enable optional history above first.';return;}if(busy||pendingMeasurements||speaking){$('historyStatus').textContent='Finish the current turn and recording analysis first.';return;}const snapshot=history.some(m=>m.role==='user')?sessionSnapshot():lastCompleted;if(!snapshot||!snapshot.messages.some(m=>m.role==='user')){$('historyStatus').textContent='No completed example conversation to save.';return;}if(!confirm('Save this non-personal example transcript and summary locally? Do not save private or clinical information.'))return;$('historyStatus').textContent=saveSnapshot(snapshot)?'Example saved locally.':'Could not save history in this browser.';renderHistory();};
function transcript(s){const box=el('div',undefined,'saved-messages');for(const m of s.messages){const row=el('div',undefined,'message '+(m.role==='user'?'user':'assistant'));row.append(el('small',m.role==='user'?'You':'Sentira'),el('div',m.content));box.append(row);}return box;}
function renderHistory(){const current=$('currentHistory');current.replaceChildren();const snapshot=history.some(m=>m.role==='user')?sessionSnapshot():lastCompleted;if(snapshot?.messages.some(m=>m.role==='user')){const card=el('article',undefined,'card');card.append(el('h3',history.some(m=>m.role==='user')?'Current conversation':'Last completed conversation'),el('p','Available during this browser session. Save only non-personal examples if needed.','small muted'));const detail=el('details'),summary=el('summary','View transcript');detail.append(summary,transcript(snapshot));card.append(detail);current.append(card);}const n=$('historyList');n.replaceChildren();n.append(el('h3','Saved conversations'));if(!stored.length){n.append(el('article',settings.save?'No saved sessions yet. End a non-personal example to save it.':'No saved sessions. Optional local history is off.','card'));return;}stored.forEach((s,i)=>{const d=el('article',undefined,'card history-card');d.append(el('h3',new Date(s.date).toLocaleString()),el('p',`${s.messages.length} messages · ${s.measurements.length} recordings`,'muted'));const detail=el('details');detail.append(el('summary','View conversation'),transcript(s));const del=el('button','Delete session','secondary'),controls=el('div',undefined,'controls');del.onclick=()=>{if(!confirm('Delete this saved session?'))return;const before=stored.slice();stored.splice(i,1);if(!persistHistory()){stored=before;$('historyStatus').textContent='Could not delete session.';}renderHistory();};controls.append(del);d.append(detail,controls);n.append(d);});}
async function processSpeech(file,automatic=false){
  if(!$('consent').checked||busy)return;
  let token=generation,epoch=liveEpoch,ticket=++measurementTicket;setBusy(true);status('Transcribing…','thinking');err('voiceMsg','');let text='',urgent=false;
  liveMeasurement=null;lastSpeechTime=null;lastReplyTime=null;$('liveMeasureNote').textContent='Measuring this recording…';renderLiveInsights();
  const sttStart=performance.now();
  const controller=new AbortController();requestController=controller;
  const watch=setTimeout(()=>controller.abort(),180000);
  try{const f=new FormData();f.append('file',file,file.name);f.append('consent','true');let d=await api('/api/audio/transcribe',{method:'POST',body:f,signal:controller.signal});
    if(token!==generation||controller.signal.aborted)return;text=d.text.slice(0,1000).trim();lastSpeechTime=(performance.now()-sttStart)/1000;renderLiveInsights();
    if(d.emergency_required===true){urgent=true;openEmergency();$('message').value='';err('voiceMsg','Emergency support is available. Live listening has stopped.');$('liveMeasureNote').textContent='Recording analysis paused.';}
    else if(!automatic){$('message').value=text;err('voiceMsg','Transcript ready. Press Enter to send.');}
  }catch(e){if(token===generation){err('voiceMsg',e.name==='AbortError'?'Transcription stopped or timed out.':e.message);$('liveMeasureNote').textContent='Recording was not transcribed.';stopLive();}}
  finally{clearTimeout(watch);if(requestController===controller)requestController=null;if(token===generation){setBusy(false);status('Idle');}}
  if(text&&!urgent&&token===generation&&$('consent').checked){
    // Audio measurement is independent of speech recognition and does not gate the conversation.
    pendingMeasurements++;syncControls();
    analyzeFile(file).then(a=>{if(token===generation&&$('consent').checked){a.wordCount=(text.match(/[A-Za-z]+(?:'[A-Za-z]+)?/g)||[]).length;a.speechRate=Number.isFinite(a.duration)&&a.duration>=1&&a.wordCount>0?60*a.wordCount/a.duration:null;recordings.push(a);if(ticket===measurementTicket){liveMeasurement=a;$('liveMeasureNote').textContent='Latest recording · actual measured values';renderLiveInsights();}renderAudio();renderSummary()}}).catch(()=>{if(token===generation&&ticket===measurementTicket){$('liveMeasureNote').textContent='Acoustic measurements unavailable for this recording.';}}).finally(()=>{if(token===generation){pendingMeasurements=Math.max(0,pendingMeasurements-1);syncControls();renderSummary()}});
  }
  if(automatic&&text&&liveActive&&epoch===liveEpoch&&token===generation)await submitTurn(text,true);
}
$('uploadSpeech').onclick=()=> $('speechFile').click();$('speechFile').onchange=e=>{let file=e.target.files[0];e.target.value='';if(file)processSpeech(file)};
// Capture PCM WAV locally; no browser Web Speech recognition or cloud service.
function wavFile(chunks,rate){let count=chunks.reduce((n,x)=>n+x.length,0),buf=new ArrayBuffer(44+count*2),v=new DataView(buf);let str=(at,t)=>{for(let i=0;i<t.length;i++)v.setUint8(at+i,t.charCodeAt(i))};str(0,'RIFF');v.setUint32(4,36+count*2,true);str(8,'WAVE');str(12,'fmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);v.setUint32(24,rate,true);v.setUint32(28,rate*2,true);v.setUint16(32,2,true);v.setUint16(34,16,true);str(36,'data');v.setUint32(40,count*2,true);let off=44;for(let chunk of chunks)for(let x of chunk){x=Math.max(-1,Math.min(1,x));v.setInt16(off,x<0?x*32768:x*32767,true);off+=2;}return new File([buf],'recording.wav',{type:'audio/wav'})}
function releaseMic(){const r=recording;recording=null;if(!r)return;r.node.onaudioprocess=null;try{r.source.disconnect();r.node.disconnect();r.mute.disconnect()}catch{}r.stream.getTracks().forEach(t=>t.stop());r.ctx.close().catch(()=>{});}
function stopLive(){liveActive=false;liveEpoch++;releaseMic();if(window.speechSynthesis)speechSynthesis.cancel();finishSpeech?.();syncControls();status('Idle');}
async function listenNext(){
  if(!liveActive||busy||speaking||pendingMic||recording||!$('consent').checked||$('emergencyDialog').open)return;
  let epoch=liveEpoch;pendingMic=true;syncControls();let stream=null,ctx=null;
  try{
    stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});
    if(!liveActive||epoch!==liveEpoch){stream.getTracks().forEach(t=>t.stop());return;}
    ctx=new AudioContext();await ctx.resume();if(!liveActive||epoch!==liveEpoch){stream.getTracks().forEach(t=>t.stop());await ctx.close();return;}
    const source=ctx.createMediaStreamSource(stream),node=ctx.createScriptProcessor(2048,1,1),mute=ctx.createGain();mute.gain.value=0;source.connect(node);node.connect(mute);mute.connect(ctx.destination);
    let chunks=[],pre=[],preN=0,seen=false,voiced=0,silence=0,recorded=0,waiting=0,noise=.004;
    const r={stream,ctx,source,node,mute};recording=r;status('Listening','listening');err('voiceMsg','Speak naturally. A short pause sends your turn automatically.');
    node.onaudioprocess=e=>{
      if(recording!==r||epoch!==liveEpoch)return;const a=new Float32Array(e.inputBuffer.getChannelData(0)),dt=a.length/ctx.sampleRate;
      let rms=Math.sqrt(a.reduce((sum,x)=>sum+x*x,0)/a.length);orb.set('listening',Math.min(1,rms*6));
      const threshold=Math.max(.012,Math.min(.06,noise*3));const voice=rms>threshold;
      if(!seen){waiting+=dt;if(!voice)noise=noise*.98+rms*.02;pre.push(a);preN+=a.length;while(preN>ctx.sampleRate*.5&&pre.length>1)preN-=pre.shift().length;voiced=voice?voiced+dt:Math.max(0,voiced-dt);if(voiced>=.16){seen=true;chunks=pre.slice();recorded=preN/ctx.sampleRate;}else if(waiting>=45){stopLive();err('voiceMsg','No speech detected. Start Live again when ready.');}return;}
      chunks.push(a);recorded+=dt;silence=voice?0:silence+dt;
      if((silence>=0.90&&recorded>=.65)||recorded>=28){const file=wavFile(chunks,ctx.sampleRate);releaseMic();processSpeech(file,true);}
    };
  }catch(e){stream?.getTracks().forEach(t=>t.stop());ctx?.close().catch(()=>{});if(epoch===liveEpoch){stopLive();err('voiceMsg','Microphone unavailable. Allow microphone access or use typed text.');}}
  finally{pendingMic=false;syncControls();}
}
$('record').onclick=async()=>{
  if(liveActive||busy||pendingMic||speaking||$('emergencyDialog').open)return;
  if(!$('consent').checked){err('voiceMsg','Consent required.');return;}
  if(!models.qwen_files||!models.chat_enabled){err('voiceMsg','Local Ollama or approved launcher unavailable. Check the server.');return;}
  if(!navigator.mediaDevices?.getUserMedia||!window.AudioContext){err('voiceMsg','Microphone unavailable. Use text or upload WAV.');return;}
  if(!models.whisper_files){err('voiceMsg','Whisper model files missing.');return;}
  liveActive=true;const epoch=++liveEpoch;syncControls();greet();err('voiceMsg','');await say(GREETING,true);if(liveActive&&epoch===liveEpoch)await listenNext();
};
$('stop').onclick=()=>{stopLive();requestController?.abort();err('voiceMsg','Live mode stopped. You can still type.');};
window.addEventListener('pagehide',()=>{stopLive();requestController?.abort()});
async function analyzeFile(file){let f=new FormData();f.append('file',file,file.name);f.append('consent','true');const controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),60000);let d;try{d=await api('/api/audio/analyze',{method:'POST',body:f,signal:controller.signal})}finally{clearTimeout(timeout)};let r=d.recording||{},t=d.acoustic_features?.technical_subset||{};return {duration:r.duration_s??null,speech:r.speech_activity_s??null,loud:r.loudness_rms_dbfs??null,pause:r.pause_ratio_percent??null,pitch:Number.isFinite(t.pitch_semitones_mean)?27.5*2**(t.pitch_semitones_mean/12):null,features:d.acoustic_features?.extracted_feature_count??null,quality:r.quality_flags||[],hnr:t.hnr_db_mean??null,jitter:t.jitter_mean??null,shimmer:t.shimmer_mean??null}}
$('analyze').onclick=async()=>{let f=$('audioFile').files[0];if(!$('audioConsent').checked||!f){err('audioError','Select a recording and confirm permission.');return}let token=generation;pendingMeasurements++;syncControls();$('analyze').disabled=true;err('audioError','Measuring recording…');try{let a=await analyzeFile(f);if(token!==generation)return;finalReport=null;recordings.push(a);renderAudio();renderSummary();err('audioError',a.features?'Analysis complete.':'Recording quality measured; eGeMAPS unavailable for this recording.')}catch(e){if(token===generation)err('audioError',e.message)}finally{if(token===generation){pendingMeasurements=Math.max(0,pendingMeasurements-1);syncControls();renderSummary()}$('analyze').disabled=false}};
const fmt=(v,unit='')=>Number.isFinite(v)?v.toFixed(1)+unit:'—',mean=k=>{let a=recordings.map(x=>x[k]).filter(Number.isFinite);return a.length?a.reduce((s,x)=>s+x,0)/a.length:null};
function table(headers,rows){let t=el('table'),head=el('thead'),hr=el('tr');headers.forEach(h=>hr.append(el('th',h)));head.append(hr);t.append(head);let body=el('tbody');rows.forEach(row=>{let tr=el('tr');row.forEach(x=>tr.append(el('td',String(x))));body.append(tr)});t.append(body);return t}
function renderLiveInsights(){
  const a=liveMeasurement||{};
  $('livePitch').textContent=fmt(a.pitch,' Hz');$('liveLoud').textContent=fmt(a.loud,' dBFS');
  $('livePause').textContent=fmt(a.pause,'%');$('liveSpeech').textContent=fmt(a.speech,' s');$('liveRate').textContent=fmt(a.speechRate,' wpm');
  $('liveStt').textContent=fmt(lastSpeechTime,' s');$('liveLlm').textContent=fmt(lastReplyTime,' s');
  $('liveFeatureCount').textContent=a.features?`eGeMAPS: ${a.features} features extracted`:'eGeMAPS: no features available for latest recording.';
}
$('liveTextDemo').onclick=async()=>{const b=$('liveTextDemo');b.disabled=true;try{const d=await api('/api/research/text-demo/study');$('liveTextResult').textContent=d.status.replaceAll('_',' ')+' — '+d.note;}catch(e){$('liveTextResult').textContent=e.message}finally{b.disabled=false}};
function renderAudio(){let cards=$('audioCards');cards.replaceChildren();for(let [k,l,u] of [['pitch','Mean pitch',' Hz'],['loud','Mean loudness',' dBFS'],['pause','Mean pause ratio','%'],['speech','Mean speech activity',' s']]){let d=el('article');d.append(el('small',l),el('strong',fmt(mean(k),u)));cards.append(d)}let n=$('audioTable');n.replaceChildren();if(recordings.length)n.append(table(['#','Duration','Pitch','Loudness','Pause','eGeMAPS','Quality flags'],recordings.map((a,i)=>[i+1,fmt(a.duration,' s'),fmt(a.pitch,' Hz'),fmt(a.loud,' dBFS'),fmt(a.pause,'%'),a.features??'—',a.quality.join(', ')||'None reported'])));else n.append(el('p','No measurements yet.','muted'));drawChart()}
function drawChart(){let canvas=$('chart'),w=canvas.clientWidth;if(!w)return;let h=230,d=Math.min(devicePixelRatio,2),c=canvas.getContext('2d');canvas.width=w*d;canvas.height=h*d;c.setTransform(d,0,0,d,0,0);let style=getComputedStyle(document.body),muted=style.getPropertyValue('--muted'),accent=style.getPropertyValue('--accent'),line=style.getPropertyValue('--line');let points=recordings.map((a,i)=>({v:a[$('metric').value],i})).filter(p=>Number.isFinite(p.v));c.clearRect(0,0,w,h);if(!points.length){c.fillStyle=muted;c.font='13px system-ui';c.textAlign='center';c.fillText('No measurements for this metric',w/2,h/2);$('chartNote').textContent='Analyze an authorized recording first.';return}let values=points.map(p=>p.v),lo=Math.min(...values),hi=Math.max(...values),pad=Math.max((hi-lo)*.15,1),left=50,right=w-16,top=20,bottom=h-26;lo-=pad;hi+=pad;let X=i=>left+(right-left)*(recordings.length===1?.5:i/(recordings.length-1)),Y=v=>bottom-(v-lo)/(hi-lo)*(bottom-top);c.font='11px system-ui';c.textAlign='right';for(let j=0;j<5;j++){let v=lo+(hi-lo)*j/4,y=Y(v);c.strokeStyle=line;c.beginPath();c.moveTo(left,y);c.lineTo(right,y);c.stroke();c.fillStyle=muted;c.fillText(v.toFixed(1),left-7,y+4)}c.strokeStyle=accent;c.lineWidth=2;c.beginPath();points.forEach((p,j)=>j?c.lineTo(X(p.i),Y(p.v)):c.moveTo(X(p.i),Y(p.v)));c.stroke();points.forEach(p=>{c.fillStyle=accent;c.beginPath();c.arc(X(p.i),Y(p.v),4,0,Math.PI*2);c.fill();c.fillStyle=muted;c.textAlign='center';c.fillText(String(p.i+1),X(p.i),bottom+16)});$('chartNote').textContent=`${points.length} actual measurements; missing values are omitted.`}
$('metric').onchange=drawChart;window.addEventListener('resize',drawChart);
let researchLoaded=false;async function loadResearch(){if(researchLoaded)return;try{let d=await api('/api/research'),n=$('researchResults');n.replaceChildren();let w=d.whisper,q=d.qwen,t=d.text_cnn,a=d.audio;let card=el('article',undefined,'card');card.append(el('h3','Whisper · FP32 LoRA'),el('p','Historical held-out development split · 100 clips / 34 speakers','muted'));card.append(table(['Metric','Base','Fine-tuned'],[['Validation WER',(w.base_validation.wer*100).toFixed(2)+'%',(w.tuned_validation.wer*100).toFixed(2)+'%'],['Validation CER',(w.base_validation.cer*100).toFixed(2)+'%',(w.tuned_validation.cer*100).toFixed(2)+'%'],['Held-out WER',(w.base_test.wer*100).toFixed(2)+'%',(w.tuned_test.wer*100).toFixed(2)+'%'],['Held-out CER',(w.base_test.cer*100).toFixed(2)+'%',(w.tuned_test.cer*100).toFixed(2)+'%']]));let bars=el('div',undefined,'report-metrics');for(let [label,before,after] of [['Held-out WER',w.base_test.wer,w.tuned_test.wer],['Held-out CER',w.base_test.cer,w.tuned_test.cer]]){let x=el('div');x.append(el('h3',label));for(let [l,v] of [['Base',before],['Tuned',after]]){x.append(el('small',l+' · '+(v*100).toFixed(2)+'%'));let track=el('div',undefined,'bar-track'),i=el('i');i.style.width=(v*100)+'%';track.append(i);x.append(track)}bars.append(x)}card.append(bars,el('p','Single-seed domain experiment; independent official test not evaluated.','small muted'));n.append(card);let qc=el('article',undefined,'card');qc.append(el('h3','Qwen · AnnoMI adapter'),table(['Metric','Base','Fine-tuned'],[['Validation loss',q.base_val_loss.toFixed(4),q.best_tuned_val_loss.toFixed(4)],['Test loss',q.base_test_loss.toFixed(4),q.tuned_test_loss.toFixed(4)],['Mean generation (s)',q.base_mean_generation_seconds.toFixed(3),q.tuned_mean_generation_seconds.toFixed(3)]]),el('p','Historical adapter experiment; not active in live conversation. Response-quality review pending. Lower loss is not clinical effectiveness.','small muted'));n.append(qc);let tc=el('article',undefined,'card');tc.append(el('h3','Scratch Text CNN'),el('p','Saved benchmark macro F1: '+(t.macro_f1*100).toFixed(2)+'% · Balanced accuracy: '+(t.balanced_accuracy*100).toFixed(2)+'%'),el('p','Reddit topic labels, not verified diagnoses. No personal classification is displayed.','muted small'));n.append(tc);let ac=el('article',undefined,'card');ac.append(el('h3','Historical audio research'),el('p','88 eGeMAPS features + Logistic Regression · Exploratory pooled AUC '+a.pooled_auc.toFixed(3)),el('p','Frozen research artifact; individual scores disabled. Independent final test not evaluated.','small muted'));n.append(ac);researchLoaded=true}catch(e){$('researchResults').textContent='Saved research metrics unavailable.'}}
function reportRecordings(){return finalReport?finalReport.measurements:recordings;}
function reportValue(rows,key,sum=false){const values=rows.map(r=>r[key]).filter(Number.isFinite);if(!values.length)return null;return values.reduce((a,b)=>a+b,0)/(sum?1:values.length);}
function renderSummary(){
  const n=$('sessionSummary'),rows=reportRecordings();n.replaceChildren();
  drawTextPatterns('liveTextPatterns',textPatterns());
  drawTextPatterns('reportTextPatterns',finalReport?finalReport.textPatterns:textPatterns());
  const turns=finalReport?finalReport.user_turn_count:history.filter(m=>m.role==='user').length;
  $('reportNote').textContent=(finalReport?'Completed session':pendingMeasurements?'Current session · analysis in progress':'Current session')+' · '+turns+' conversation turns';
  if(!rows.length){n.append(el('p','No voice recordings analyzed yet.','muted'));return;}
  
  const grid=el('div',undefined,'report-voice-grid');
  for(const [label,key,unit,sum,explanation] of [
    ['Average pitch','pitch',' Hz',false,'How high or low the voice sounded.'],
    ['Average loudness','loud',' dBFS',false,'Recorded sound level relative to full scale.'],
    ['Average pause share','pause','%',false,'Share of recording spent without detected speech.'],
    ['Total speaking time','speech',' s',true,'Detected speech across recordings.']]){
    const value=reportValue(rows,key,sum),card=el('div',undefined,'report-voice-item');card.append(el('small',label),el('strong',Number.isFinite(value)?fmt(value,unit):'Not available'));grid.append(card);
  }
  const rateRows=rows.filter(r=>Number.isFinite(r.speechRate)&&Number.isFinite(r.wordCount)&&Number.isFinite(r.duration)&&r.duration>0);
  const rate=rateRows.length?60*rateRows.reduce((s,r)=>s+r.wordCount,0)/rateRows.reduce((s,r)=>s+r.duration,0):null;
  const rateCard=el('div',undefined,'report-voice-item');rateCard.append(el('small','Speech rate (estimated)'),el('strong',Number.isFinite(rate)?fmt(rate,' wpm'):'Not available'));grid.append(rateCard);
  n.append(grid);
}
$('export').onclick=()=>{const report={report_type:'Non-clinical session text patterns and voice measurements',conversation_text_patterns:finalReport?finalReport.textPatterns:textPatterns(),condition_assessment:'not_assessed',disease_probability:null,recordings:reportRecordings(),separate_fictional_research_example:researchScoreReport};let blob=new Blob([JSON.stringify(report,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),a=el('a');a.href=url;a.download='sentira_session_report.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
$('print').onclick=()=>window.print();$('textDemo').onclick=async()=>{try{let d=await api('/api/research/text-demo/study');$('textResult').textContent=`${d.status.replaceAll('_',' ')} — ${d.note}`}catch(e){$('textResult').textContent=e.message}};

let researchScoreReport=null, researchStarted=false, researchPending=false;
function ensureResearchScores(){if(!researchStarted){researchStarted=true;void runResearchScores();}}
const researchLabels={depression:'Depression',anxiety:'Anxiety',ocd:'OCD',ptsd:'PTSD',other:'Other'};
function clearResearchScores(){researchScoreReport=null;$('researchScoreResults').replaceChildren();renderLiveResearchPlaceholder();$('printResearchScores').disabled=true;$('exportResearchScores').disabled=true;}
async function runResearchScores(){
  if(researchPending)return;researchStarted=true;researchPending=true;
  const button=$('runResearchScores'), liveButton=$('liveResearchRun');clearResearchScores();button.hidden=true;liveButton.hidden=true;button.disabled=true;liveButton.disabled=true;$('liveResearchStatus').textContent='Loading research scores…';
  $('researchScoreStatus').textContent='Loading research scores…';
  try{
    const turn=2; // Fixed non-personal research text; never use session history.
    const data=await api('/api/research/dialogue-demo/'+turn);
    const scores=data.topic_scores;
    if(data.status!=='inference_completed'||!scores)throw Error('Research model inference unavailable: '+data.status);
    const entries=Object.keys(researchLabels).map(k=>[k,scores[k]]);
    if(entries.some(([,v])=>!Number.isFinite(v)||v<0||v>1)||Math.abs(entries.reduce((sum,[,v])=>sum+v,0)-1)>.005)throw Error('Invalid research model scores.');
    const max=Math.max(...entries.map(([,v])=>v));const leaders=entries.filter(([,v])=>v===max).map(([k])=>researchLabels[k]);
    const sorted=entries.map(([,v])=>v).sort((a,b)=>b-a);
    const clear=max>=.72&&max-sorted[1]>=.22;
    const n=$('researchScoreResults');
    for(const [key,value] of entries){const row=el('div',undefined,'topic-score'),head=el('div',undefined,'section-head');head.append(el('span',researchLabels[key]),el('strong',(value*100).toFixed(1)+'%'));const track=el('div',undefined,'bar-track'),bar=el('i');bar.style.width=(value*100)+'%';track.append(bar);row.append(head,track);n.append(row);}
    n.append(el('p','Highest-scoring text category: '+leaders.join(' / ')+' · '+(max*100).toFixed(1)+'%','small muted'));
    researchScoreReport={report_type:'AI-generated fictional research example only',example: data.sample, example_id:turn,text_category_scores_percent:Object.fromEntries(entries.map(([k,v])=>[k,Math.round(v*1000)/10])),highest_scoring_text_categories:leaders,highest_score_percent:Math.round(max*1000)/10,exploratory_dataset_pattern:clear?'clear':'unclear',individual_disease_prediction:null,warning:'Not a clinical assessment. Any future clinical use requires independent validation and qualified psychiatrist review.'};
    $('researchScoreStatus').textContent='';$('liveResearchStatus').textContent='';for(const id of ['liveResearchResults','reportResearchResults'])$(id).replaceChildren(...Array.from(n.children,child=>child.cloneNode(true)));$('printResearchScores').disabled=false;$('exportResearchScores').disabled=false;
  }catch(e){clearResearchScores();$('researchScoreStatus').textContent=e.message;$('liveResearchStatus').textContent=e.message;button.hidden=false;liveButton.hidden=false;}
  finally{researchPending=false;button.disabled=false;liveButton.disabled=false;}
}
function renderLiveResearchPlaceholder(){for(const id of ['liveResearchResults','reportResearchResults']){const n=$(id);n.replaceChildren();for(const name of Object.values(researchLabels)){const row=el('div',undefined,'topic-score'),head=el('div',undefined,'section-head');head.append(el('span',name),el('strong','— %'));const track=el('div',undefined,'bar-track');row.append(head,track);n.append(row);}}$('liveResearchStatus').textContent='';}
$('runResearchScores').onclick=runResearchScores;
$('liveResearchRun').onclick=runResearchScores;
renderLiveResearchPlaceholder();
$('printResearchScores').onclick=()=>{if(researchScoreReport)window.print();};
$('exportResearchScores').onclick=()=>{if(!researchScoreReport)return;const url=URL.createObjectURL(new Blob([JSON.stringify(researchScoreReport,null,2)],{type:'application/json'}));const a=el('a');a.href=url;a.download='sentira_controlled_research_report.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};

renderAudio();renderSummary();renderLiveInsights();syncControls();

route();
