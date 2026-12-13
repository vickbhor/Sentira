"""Sentira local research workspace API."""
from pathlib import Path
import json, os, hashlib, logging, time
from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field
import runtime, safety
from research_core import decode_audio_bytes, MODEL_SHA256
from live_audio import acoustic_context
import aura_topic_model

ROOT = Path(__file__).resolve().parents[1]
app = FastAPI(title='Sentira Research Workspace', version='1.0.0', docs_url=None, redoc_url=None)
app.mount('/assets', StaticFiles(directory=ROOT/'frontend'/'assets'), name='assets')

@app.middleware('http')
async def local_only(request: Request, call_next):
    # Reject browser requests from other sites; launch on loopback only.
    host = request.headers.get('host','').split(':')[0]
    origin = request.headers.get('origin')
    if host not in ('localhost','127.0.0.1','testserver') or (origin and origin != f'{request.url.scheme}://{request.headers.get("host")}'):
        return JSONResponse({'detail':'Local same-origin access only.'}, status_code=403)
    response = await call_next(request)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'"
    return response

@app.get('/')
def home(): return FileResponse(ROOT/'frontend'/'index.html')

@app.get('/api/status')
def status():
    historical = runtime.MODELS/'research'/'phase3_full_egemaps_research_only.joblib'
    return {'whisper_files':runtime.available('whisper'), 'qwen_files':runtime.available('qwen'),
            'whisper_loaded':bool(runtime.whisper.cache_info().currsize), 'qwen_loaded':False, 'qwen_variant':'base_instruct', 'qwen_runtime':runtime.QWEN_RUNTIME,
            'text_cnn_file':aura_topic_model.status()['trained_weights_available'],
            'historical_audio_artifact': historical.is_file() and hashlib.sha256(historical.read_bytes()).hexdigest()==MODEL_SHA256,
            'revision':'sentira-auto-analysis-1','local_only':True,'clinical_validation':False,'whisper_variant':'fine_tuned_lora','chat_enabled':os.getenv('SENTIRA_ENABLE_EXPERIMENTAL_CHAT','0')=='1'}

@app.get('/api/research')
def research(): return json.loads((ROOT/'docs'/'metrics.json').read_text())

class Turn(BaseModel):
    message: str = Field(min_length=1,max_length=1000)
    history: list[dict] = Field(default_factory=list,max_length=12)
    consent: bool = False
    mode: str = 'model'

@app.post('/api/conversation')
def conversation(body:Turn):
    if not body.consent: raise HTTPException(403,'Session consent required.')
    message=body.message.strip()
    if not message: raise HTTPException(422,'Enter a message.')
    blocked=safety.guard(message)
    if blocked == safety.EMERGENCY:
        return {'reply':blocked,'engine':'safety notice','emergency_required':True}
    if blocked:
        school_reply=safety.academic_worry_support(message)
        if school_reply: return {'reply':school_reply,'engine':'everyday support (scripted)'}
        checkin=safety.first_everyday_checkin(message, body.history)
        if checkin: return {'reply':checkin,'engine':'everyday support (scripted)'}
        return {'reply':blocked,'engine':'safety notice'}
    school_reply=safety.academic_worry_support(message)
    if school_reply: return {'reply':school_reply,'engine':'everyday support (scripted)'}
    everyday=safety.everyday_support(message)
    if everyday: return {'reply':everyday,'engine':'everyday support (scripted)'}
    if os.getenv('SENTIRA_ENABLE_EXPERIMENTAL_CHAT','0')!='1':
        raise HTTPException(403,'Local model demonstration is disabled. Start the approved research launcher.')
    identity=safety.project_identity(message)
    if identity: return {'reply':identity,'engine':'Sentira introduction (scripted)'}
    history=[]
    for row in body.history[-8:]:
        text=str(row.get('content',''))[:1000]
        if row.get('role') in ('user','assistant') and not safety.guard(text): history.append({'role':row['role'],'content':text})
    start=time.perf_counter()
    try: reply=runtime.generate(history,message)
    except (RuntimeError,ImportError,OSError,ValueError) as exc:
        logging.getLogger('uvicorn.error').exception('Local Qwen inference failed')
        raise HTTPException(503,'Local Qwen inference unavailable. Check model installation and memory.') from exc
    checked=safety.safe_output(reply)
    engine='Qwen Instruct (Ollama)' if checked==reply else 'response safeguard (scripted)'
    return {'reply':checked,'engine':engine,'response_seconds':round(time.perf_counter()-start,2)}

async def checked_upload(file, consent):
    if not consent: raise HTTPException(403,'Confirm permission to process this recording.')
    raw=await file.read(20*1024*1024+1)
    if not raw or len(raw)>20*1024*1024: raise HTTPException(413,'Upload a nonempty recording under 20 MB.')
    name=Path(file.filename or 'recording.wav').name
    return raw,name

@app.post('/api/audio/analyze')
async def analyze(file:UploadFile=File(...),consent:bool=Form(False)):
    raw,name=await checked_upload(file,consent)
    try: return await run_in_threadpool(acoustic_context,raw,name)
    except (ValueError,RuntimeError,ImportError) as exc: raise HTTPException(422,'Audio analysis unavailable. Check the format and dependencies.') from exc

@app.post('/api/audio/transcribe')
async def transcribe(file:UploadFile=File(...),consent:bool=Form(False)):
    raw,name=await checked_upload(file,consent)
    try:
        y=await run_in_threadpool(decode_audio_bytes,raw,Path(name).suffix.lower())
        text=await run_in_threadpool(runtime.transcribe,y)
    except ValueError as exc: raise HTTPException(422,str(exc)) from exc
    except (RuntimeError,ImportError,OSError) as exc: raise HTTPException(503,'Local Whisper unavailable. Check model installation and memory.') from exc
    return {'text':text,'engine':'Whisper Base (fine-tuned LoRA)','review_required':True,'emergency_required':bool(safety.URGENT.search(text))}

# The text model is restricted to fixed, non-personal examples; it is not called on user messages.
SAMPLES={'study':'The university library opens in the morning and students read books and prepare notes for class.',
         'garden':'The garden has several plants growing near the window and we water them every morning.'}
@app.get('/api/research/text-demo/{sample}')
def text_demo(sample:str):
    if sample not in SAMPLES: raise HTTPException(404,'Unknown research sample.')
    result=aura_topic_model.infer(SAMPLES[sample])
    # Scores are exposed only for these immutable, non-personal sample texts.
    completed = result['status'] in ('research_text_pattern','no_clear_dataset_pattern')
    return {'sample':SAMPLES[sample], 'status':'inference_completed' if completed else result['status'],
            'topic_scores':result.get('probabilities') if completed else None,
            'note':'Fixed example: Reddit text category scores only. Not disease chances or a session result.'}


# Pre-authored fictional dialogue: no request text, transcript, or live-session state is used.
FICTIONAL_TURNS = (
    ('The library has a collection of books about psychology, science and history. The fictional class is organizing a reading list for a project.', 'Let us organize the reading list by topic.'),
    ('The fictional class reads an article about how researchers study persistent worry, attention, and repetitive thoughts using questionnaires and interviews.', 'That is a research topic to discuss in the class.'),
    ('The fictional class compares articles on mood, sleep, daily routines and the importance of professional evaluation in mental health research.', 'These articles discuss several topics, not individual diagnoses.'),
)

@app.get('/api/research/dialogue-demo/{turn}')
def dialogue_demo(turn:int):
    if not 1 <= turn <= len(FICTIONAL_TURNS):
        raise HTTPException(404, 'Unknown fictional turn.')
    sample, reply = FICTIONAL_TURNS[turn-1]
    result = aura_topic_model.infer(sample)
    completed = result['status'] in ('research_text_pattern','no_clear_dataset_pattern')
    return {'turn':turn, 'total':len(FICTIONAL_TURNS), 'sample':sample, 'reply':reply,
            'status':'inference_completed' if completed else result['status'],
            'topic_scores':result.get('probabilities') if completed else None,
            'note':'Fictional dialogue only. Text category scores, not disease chances.'}
