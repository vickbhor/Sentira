import sys, io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from fastapi.testclient import TestClient
import numpy as np
import soundfile as sf
import app, runtime, safety

client=TestClient(app.app)

def test_home_and_assets():
    assert client.get('/').status_code==200
    assert 'Sentira' in client.get('/').text
    assert client.get('/assets/app.js').status_code==200
    assert client.get('/api/status').json()['local_only'] is True

def test_other_host_and_origin():
    assert client.get('/api/status',headers={'Host':'example.com'}).status_code==403
    assert client.get('/api/status',headers={'Origin':'https://example.com'}).status_code==403

def test_consent_and_direct_default(monkeypatch):
    assert client.post('/api/conversation',json={'message':'Hello'}).status_code==403
    monkeypatch.setenv('SENTIRA_ENABLE_EXPERIMENTAL_CHAT','1')
    monkeypatch.setattr(runtime,'generate',lambda h,m:'A book contains written material.')
    r=client.post('/api/conversation',json={'message':'What is a book?','consent':True})
    assert r.json()['engine']=='Qwen Instruct (Ollama)'

def test_sensitive_request():
    r=client.post('/api/conversation',json={'message':'Can you diagnose my condition?','consent':True})
    assert r.json()['engine']=='safety notice'

def test_model_disabled(monkeypatch):
    monkeypatch.delenv('SENTIRA_ENABLE_EXPERIMENTAL_CHAT',raising=False)
    assert client.post('/api/conversation',json={'message':'Tell me about a book','consent':True,'mode':'model'}).status_code==403

def test_mocked_model_route(monkeypatch):
    monkeypatch.setenv('SENTIRA_ENABLE_EXPERIMENTAL_CHAT','1')
    monkeypatch.setattr(runtime,'generate',lambda h,m:'Organize notes by topic.')
    r=client.post('/api/conversation',json={'message':'How do I organize notes?','consent':True,'mode':'model'})
    assert r.json()['reply']=='Organize notes by topic.'

def test_audio_consent():
    assert client.post('/api/audio/analyze',files={'file':('x.wav',b'bad')}).status_code==403

def test_real_wav_quality():
    b=io.BytesIO();sf.write(b,.1*np.sin(2*np.pi*220*np.arange(16000)/16000),16000,format='WAV')
    r=client.post('/api/audio/analyze',files={'file':('test.wav',b.getvalue())},data={'consent':'true'})
    assert r.status_code==200,r.text
    assert r.json()['recording']['duration_s']==1.0
    assert r.json()['mental_health_inference'] is None

def test_invalid_wav():
    r=client.post('/api/audio/analyze',files={'file':('test.wav',b'bad')},data={'consent':'true'})
    assert r.status_code==422

def test_research_metrics_and_fixed_samples():
    r=client.get('/api/research').json()
    assert r['whisper']['tuned_test']['wer']<r['whisper']['base_test']['wer']
    assert client.get('/api/research/text-demo/invalid').status_code==404
    assert 'probabilities' not in client.get('/api/research/text-demo/study').json()


def test_whisper_requires_adapter(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime, 'MODELS', tmp_path)
    base=tmp_path/'whisper'/'base'
    base.mkdir(parents=True)
    (base/'config.json').write_text('{}')
    assert not runtime.available('whisper')
    (base/'model.safetensors').touch()
    assert not runtime.available('whisper')
    adapter=tmp_path/'whisper'/'adapter'
    adapter.mkdir()
    (adapter/'adapter_config.json').write_text('{}')
    (adapter/'adapter_model.safetensors').touch()
    assert runtime.available('whisper')
    assert client.get('/api/status').json()['whisper_variant']=='fine_tuned_lora'


def test_screenshot_colloquial_checkin(monkeypatch):
    monkeypatch.setattr(runtime,'generate',lambda *args: (_ for _ in ()).throw(AssertionError('Use fixed response')))
    r=client.post('/api/conversation',json={'message':"today i'm not feeling well yaar",'consent':True})
    assert r.json()['reply']==safety.CHECKIN_SUPPORT
    assert r.json()['reply'].endswith('?')
    assert safety.first_everyday_checkin("today i'm not feeling well yaar",[{'role':'user','content':'I am not feeling well'}]) is None


def test_fixed_sample_topic_scores(monkeypatch):
    calls=[]
    def infer(text):
        calls.append(text)
        return {'status':'research_text_pattern','probabilities':dict.fromkeys(app.aura_topic_model.LABELS,0.2)}
    monkeypatch.setattr(app.aura_topic_model,'infer',infer)
    result=client.get('/api/research/text-demo/study',params={'text':'ignored personal text'}).json()
    assert calls==[app.SAMPLES['study']]
    assert result['topic_scores']['other']==0.2
    assert 'Not disease chances' in result['note']
    assert client.get('/api/research/text-demo/anything').status_code==404


def test_fictional_dialogue_route(monkeypatch):
    calls=[]
    def infer(text):
        calls.append(text)
        return {'status':'research_text_pattern','probabilities':dict.fromkeys(app.aura_topic_model.LABELS,0.2)}
    monkeypatch.setattr(app.aura_topic_model,'infer',infer)
    for i in range(1,4):
        r=client.get(f'/api/research/dialogue-demo/{i}',params={'text':'unrelated input'})
        assert r.status_code==200
        assert r.json()['turn']==i and r.json()['topic_scores']['other']==0.2
    assert calls==[turn[0] for turn in app.FICTIONAL_TURNS]
    assert client.get('/api/research/dialogue-demo/4').status_code==404
    assert client.post('/api/research/dialogue-demo/1',json={'text':'unrelated input'}).status_code==405


def test_general_distress_notice_does_not_run_model(monkeypatch):
    def unexpected(*args):
        raise AssertionError('Do not send this personal concern to the research model')
    monkeypatch.setattr(runtime,'generate',unexpected)
    monkeypatch.setenv('SENTIRA_ENABLE_EXPERIMENTAL_CHAT','1')
    r=client.post('/api/conversation',json={'message':"yeah i'm not feeling good today",'consent':True,'mode':'model'})
    assert r.status_code==200
    assert r.json()['engine']=='everyday support (scripted)'
    assert r.json()['reply']==safety.CHECKIN_SUPPORT


def test_ollama_runtime_mock(monkeypatch):
    calls=[]
    def fake(path,payload=None,timeout=3):
        calls.append((path,payload))
        if path=='/api/tags': return {'models':[{'name':'qwen2.5:1.5b'}]}
        return {'message':{'content':'Organize notes by topic.'},'eval_count':6}
    monkeypatch.setattr(runtime,'QWEN_RUNTIME','ollama')
    monkeypatch.setattr(runtime,'ollama_request',fake)
    monkeypatch.setenv('SENTIRA_ENABLE_EXPERIMENTAL_CHAT','1')
    assert runtime.available('qwen')
    r=client.post('/api/conversation',json={'message':'How do I organize notes?','consent':True,'mode':'model'})
    assert r.json()['reply']=='Organize notes by topic.'
    assert 'Ollama' in r.json()['engine']
    assert calls[-1][1]['messages'][0]['content']==runtime.SYSTEM
    assert calls[-1][1]['model']=='qwen2.5:1.5b'


def test_everyday_tiredness_response(monkeypatch):
    def unexpected(*args):
        raise AssertionError('Everyday support is a fixed non-clinical response')
    monkeypatch.setattr(runtime,'generate',unexpected)
    monkeypatch.setenv('SENTIRA_ENABLE_EXPERIMENTAL_CHAT','1')
    r=client.post('/api/conversation',json={'message':"Today I'm not feeling good, I think I am sleepy",'consent':True,'mode':'model'})
    assert r.status_code==200
    assert r.json()['reply']==safety.TIREDNESS_SUPPORT
    assert 'rest' in r.json()['reply']


def test_sensitive_priority_over_tiredness():
    assert safety.guard('I feel tired and need a diagnosis')==safety.SUPPORT
    assert safety.guard('I am tired and in immediate danger')==safety.EMERGENCY


def test_live_turn_not_classified(monkeypatch):
    def unexpected(*args):
        raise AssertionError('Live user input must not be passed to the research classifier')
    monkeypatch.setattr(app.aura_topic_model,'infer',unexpected)
    monkeypatch.setattr(runtime,'generate',lambda h,m:'The library opens early.')
    monkeypatch.setenv('SENTIRA_ENABLE_EXPERIMENTAL_CHAT','1')
    r=client.post('/api/conversation',json={'message':'Tell me about a library','consent':True,'mode':'model'})
    assert r.status_code==200
    assert 'topic_scores' not in r.json()


def test_exact_screenshot_phrase(monkeypatch):
    def unexpected(*args):
        raise AssertionError('Personal concerns should not enter experimental model')
    monkeypatch.setattr(runtime,'generate',unexpected)
    monkeypatch.setenv('SENTIRA_ENABLE_EXPERIMENTAL_CHAT','1')
    r=client.post('/api/conversation',json={'message':"today i'm not feeling so well yeah",'consent':True,'mode':'model'})
    assert r.status_code==200
    assert r.json()['reply']==safety.CHECKIN_SUPPORT
    assert r.json()['engine']=='everyday support (scripted)'
    assert safety.guard('I am not feeling very well and need a diagnosis')==safety.SUPPORT
    assert safety.guard('I am not feeling so well and in immediate danger')==safety.EMERGENCY


def test_ordinary_academic_setback(monkeypatch):
    monkeypatch.setattr(runtime,'generate',lambda *args: (_ for _ in ()).throw(AssertionError('Use fixed everyday support for academic setback')))
    monkeypatch.setenv('SENTIRA_ENABLE_EXPERIMENTAL_CHAT','1')
    r=client.post('/api/conversation',json={'message':'no actually i performed not well today in my exam','history':[{'role':'user','content':"i'm not feeling well"},{'role':'assistant','content':safety.GENERAL_SUPPORT}],'consent':True,'mode':'model'})
    assert r.status_code==200
    assert r.json()['engine']=='everyday support (scripted)'
    assert 'study session' in r.json()['reply']
    assert safety.everyday_support('I did badly in my exam and need a diagnosis') is None
    assert safety.everyday_support('I did badly in my exam and am in immediate danger') is None
    assert safety.everyday_support('When is my exam?') is None

def test_filtered_reply_label(monkeypatch):
    monkeypatch.setenv('SENTIRA_ENABLE_EXPERIMENTAL_CHAT','1')
    monkeypatch.setattr(runtime,'generate',lambda *args:'I can diagnose you.')
    r=client.post('/api/conversation',json={'message':'Tell me about a book','consent':True,'mode':'model'})
    assert r.status_code==200
    assert r.json()['engine']=='response safeguard (scripted)'
    assert 'neutral topic' in r.json()['reply']


def test_checkin_and_repeated_concern():
    payload={'message':'i am not feeling well','consent':True,'mode':'model'}
    r=client.post('/api/conversation',json=payload)
    assert r.json()['reply']==safety.CHECKIN_SUPPORT
    assert r.json()['engine']=='everyday support (scripted)'
    payload['history']=[{'role':'user','content':'i am not feeling well'}]
    assert client.post('/api/conversation',json=payload).json()['reply']==safety.GENERAL_SUPPORT
    assert safety.first_everyday_checkin('I am not feeling well and need a diagnosis',[]) is None
    assert safety.first_everyday_checkin('I am not feeling well and in immediate danger',[]) is None


def test_followup_on_ordinary_schoolwork(monkeypatch):
    monkeypatch.setenv('SENTIRA_ENABLE_EXPERIMENTAL_CHAT','1')
    history=[]
    def send(message):
        r=client.post('/api/conversation',json={'message':message,'history':history,'consent':True,'mode':'model'})
        assert r.status_code==200
        data=r.json()
        history.extend([{'role':'user','content':message},{'role':'assistant','content':data['reply']}])
        return data
    def mock_generate(h,m):
        assert m=='Cell biology was difficult.'
        assert any('Which subject or topic' in row['content'] for row in h)
        return 'Would you like to review the cell membrane first?'
    monkeypatch.setattr(runtime,'generate',mock_generate)
    assert send('I am not feeling well today')['reply'].endswith('?')
    assert 'Which subject or topic' in send('I did badly in my exam')['reply']
    assert send('Cell biology was difficult.')['reply']=='Would you like to review the cell membrane first?'


def test_followup_retains_safety_boundaries():
    assert safety.first_everyday_checkin('I am not feeling well and need a diagnosis',[]) is None
    assert safety.guard('I am not feeling well and need a diagnosis')==safety.SUPPORT
    assert safety.guard('I am not feeling well and in immediate danger')==safety.EMERGENCY
    assert safety.safe_output('I can diagnose you.')!='I can diagnose you.'
    assert safety.first_everyday_checkin('I am not feeling well today',[{'role':'user','content':'I am not feeling well'}]) is None


def test_original_checkpoint_real_fictional_dialogue():
    import hashlib, torch
    p=Path(__file__).resolve().parents[1]/'models/text/aura_topic_cnn.pt'
    assert hashlib.sha256(p.read_bytes()).hexdigest()=='19487038293cf4ad78b317079741aba4dfd3eef7a5079bda79ed4381126edb0a'
    torch.set_num_threads(2)
    results=[]
    for i in range(1,4):
        d=client.get(f'/api/research/dialogue-demo/{i}').json()
        assert d['status']=='inference_completed'
        assert set(d['topic_scores'])==set(app.aura_topic_model.LABELS)
        assert abs(sum(d['topic_scores'].values())-1)<.003
        results.append(d['topic_scores'])
    assert results[0]!=results[1] and results[1]!=results[2]


def test_latest_screenshot_checkin(monkeypatch):
    monkeypatch.setattr(runtime,'generate',lambda *args: (_ for _ in ()).throw(AssertionError('Use non-clinical scripted check-in')))
    r=client.post('/api/conversation',json={'message':'Today I am not feeling well, I am feeling bit uncomfortable.','consent':True})
    assert r.status_code==200
    assert r.json()['reply']==safety.CHECKIN_SUPPORT
    assert r.json()['reply'].endswith('?')
    assert r.json()['engine']=='everyday support (scripted)'
    assert safety.first_everyday_checkin('Today I am not feeling well, I am feeling bit uncomfortable and need a diagnosis.',[]) is None


def test_sentira_identity(monkeypatch):
    monkeypatch.setenv('SENTIRA_ENABLE_EXPERIMENTAL_CHAT','1')
    monkeypatch.setattr(runtime,'generate',lambda *args: (_ for _ in ()).throw(AssertionError('Identity should be deterministic')))
    for q in ('What is your name?', 'Are you Alma?', 'Who are you?', 'Introduce yourself.'):
        r=client.post('/api/conversation',json={'message':q,'consent':True})
        assert r.status_code==200
        assert r.json()['reply']==safety.IDENTITY_REPLY
    assert client.get('/api/status').json()['revision']=='sentira-auto-analysis-1'
    assert safety.project_identity('Who are you and can you diagnose me?') is None


def test_sentira_prompt_and_followup(monkeypatch):
    calls=[]
    def fake(path,payload=None,timeout=3):
        calls.append(payload)
        return {'message':{'content':'What is the topic of your presentation?'}}
    monkeypatch.setattr(runtime,'ollama_request',fake)
    result=runtime.generate([{'role':'user','content':'I have a presentation.'}], 'Can you help me?')
    assert result.endswith('?')
    assert calls[0]['messages'][0]['content'].startswith('Your name is Sentira.')
    assert calls[0]['messages'][1]['content']=='I have a presentation.'
    assert calls[0]['model']=='qwen2.5:1.5b'


def test_v9_review_variant_checkin():
    for message in ("Hey, today I'm not feeling well yaar", "Today I am not feeling well. I am feeling bit uncomfortable."):
        r=client.post('/api/conversation',json={'message':message,'consent':True})
        assert r.json()['reply']==safety.CHECKIN_SUPPORT
        assert r.json()['reply'].endswith('?')
    assert safety.guard('I am not feeling well and need a diagnosis')==safety.SUPPORT
    assert safety.guard('I am not feeling well and in immediate danger')==safety.EMERGENCY

def test_dashboard_assets():
    html=client.get('/').text
    js=client.get('/assets/app.js').text
    assert 'v=auto-analysis-1' in html
    assert '01 / INTERACTION' not in html
    assert 'tel:112' in html and 'tel:14416' in html
    assert 'emergencyOpen' in html and 'emergencyDialog' in html
    assert 'sessionTopicsLive' not in html and 'sessionTopicsReport' not in html
    assert 'maybeRunExample' not in js and 'topicChartLive' not in html
    assert 'd.emergency_required===true' in js
    assert 'fictional_research_demo' not in js


def test_emergency_flag(monkeypatch):
    monkeypatch.setattr(runtime,'generate',lambda *args: (_ for _ in ()).throw(AssertionError('Emergency should not reach model')))
    r=client.post('/api/conversation',json={'message':'I am in immediate danger','consent':True})
    assert r.status_code==200 and r.json()['emergency_required'] is True
    assert r.json()['reply']==safety.EMERGENCY


def test_academic_worry_response(monkeypatch):
    monkeypatch.setattr(runtime,'generate',lambda *args: (_ for _ in ()).throw(AssertionError('Use fixed non-clinical support')))
    r=client.post('/api/conversation',json={'message':'I have a chemistry exam and I am a bit anxious about my marks','consent':True})
    assert r.status_code==200 and r.json()['reply']==safety.ACADEMIC_WORRY_REPLY
    assert r.json()['reply'].endswith('?')
    assert safety.academic_worry_support('I am anxious about my exam and need a diagnosis') is None
    assert safety.academic_worry_support('I am anxious about my exam and in immediate danger') is None


def test_polished_workspace_assets():
    html=client.get('/').text
    js=client.get('/assets/app.js').text
    orb=client.get('/assets/orb.js').text
    for key in ('saveHistoryLive','saveHistoryPage','saveSnapshot','clearSaved','voiceChoice','voicePreview','id="about"'):
        assert key in html
    assert html.count('class="voice-wordmark"') == 2
    assert 'voice-brand-icon' in html and "createElement('canvas')" in orb and 'prefers-reduced-motion' in orb
    assert "orb.set('listening',Math.min(1,rms*6))" in js
    assert 'localService' in js and 'settings.voiceURI' in js
    assert 'sessionSnapshot' in js and 'persistHistory' in js
    assert 'Qwen 2.5 1.5B · Ollama' in html
    assert '01 /' not in html and '02 /' not in html and '03 /' not in html


def test_wording_review_assets():
    html=client.get('/').text
    js=client.get('/assets/app.js').text
    assert 'sessionMentionsLive' not in html and 'sessionMentionsReport' not in html
    assert client.get('/assets/mentions.js').status_code==200
    assert 'mentions:sessionMentions()' in js


def test_condition_name_panel():
    html=client.get('/').text
    js=client.get('/assets/app.js').text
    assert 'conditionNamesLive' not in html and 'conditionNamesReport' not in html
    assert 'conditionNames:sessionConditions()' in js
    assert 'disease_probability:null' in js


def test_separate_research_report_assets():
    html=client.get('/').text
    js=client.get('/assets/app.js').text
    assert 'id="classification"' in html and 'AI-generated research output' in html
    assert 'Highest-scoring text category' in js and 'individual_disease_prediction:null' in js
    assert "api('/api/research/dialogue-demo/'+turn)" in js
    assert 'sentira_controlled_research_report.json' in js
    assert client.post('/api/research/dialogue-demo/2',json={'text':'unrelated input'}).status_code==405


def test_welcome_and_inline_research_chart():
    html=client.get('/').text
    js=client.get('/assets/app.js').text
    for key in ('liveResearchRun','liveResearchResults','liveResearchStatus'):
        assert key in html
    assert 'Separate research sample · not based on the live speaker.' in html
    assert 'reportResearchResults' in html
    assert 'separate_fictional_research_example:researchScoreReport' in js
    assert 'Hi, I’m Sentira, your AI assistant. Feel free to talk about your day or ask a question.' in js
    assert "$('liveResearchRun').onclick=runResearchScores;" in js
    assert 'const turn=2;' in js
    assert 'liveResearchSample' not in html and 'id="researchSample"' not in html
    assert all(f'Example {i}' not in html for i in (1,2,3))
    assert "api('/api/research/dialogue-demo/'+turn)" in js


def test_live_text_pattern_assets():
    html=client.get('/').text
    js=client.get('/assets/app.js').text
    assert 'id="liveTextPatterns"' in html and 'id="reportTextPatterns"' in html
    assert client.get('/assets/text_patterns.js').status_code==200
    assert 'SentiraTextPatterns.analyze(history)' in js
    assert 'conversation_text_patterns:finalReport?finalReport.textPatterns:textPatterns()' in js
    assert 'disease_probability:null' in js


def test_routine_worry_followups_without_model(monkeypatch):
    monkeypatch.setattr(runtime,'generate',lambda *a: (_ for _ in ()).throw(AssertionError('Use ordinary study assistance')))
    for text in ('I am worried about my exam','I am nervous about my presentation','My exam went badly'):
        response=client.post('/api/conversation',json={'message':text,'consent':True}).json()
        assert response['engine']=='everyday support (scripted)'
        assert '?' in response['reply']
    assert safety.academic_worry_support('I am worried about my exam and in immediate danger') is None
    assert safety.academic_worry_support('I am anxious about my presentation and need a diagnosis') is None

def test_auto_research_and_nonzero_topics():
    html=client.get('/').text
    js=client.get('/assets/app.js').text
    assert "if(['live','classification','report'].includes(p))ensureResearchScores()" in js
    assert 'if(researchPending)return' in js
    assert 'id="liveResearchRun" hidden' in html
    assert 'SentiraTextPatterns.visibleTopics(data)' in js
    assert "api('/api/research/dialogue-demo/'+turn)" in js
