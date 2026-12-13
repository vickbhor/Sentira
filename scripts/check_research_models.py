"""Verify the original checkpoints without user recordings or personal text."""
import hashlib, sys, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
import aura_topic_model as cnn
import numpy as np
import torch
from research_core import MODEL_SHA256
TEXT_SHA='19487038293cf4ad78b317079741aba4dfd3eef7a5079bda79ed4381126edb0a'

def verify_text():
    p=ROOT/'models/text/aura_topic_cnn.pt'
    assert hashlib.sha256(p.read_bytes()).hexdigest()==TEXT_SHA,'Original CNN checksum mismatch'
    ck=torch.load(p,map_location='cpu',weights_only=True)
    net,vocab,config=cnn._load_checkpoint(str(p))
    samples=[
      'The library has a collection of books about psychology, science and history. The fictional class is organizing a reading list for a project.',
      'The fictional class reads an article about how researchers study persistent worry, attention, and repetitive thoughts using questionnaires and interviews.',
      'The fictional class compares articles on mood, sleep, daily routines and the importance of professional evaluation in mental health research.'
    ]
    x=torch.tensor([cnn.encode(s,vocab,config['max_words']) for s in samples])
    with torch.inference_mode():
        a=net(x).softmax(1); b=net(x).softmax(1)
    assert a.shape==(3,5) and torch.isfinite(a).all() and torch.allclose(a.sum(1),torch.ones(3))
    assert torch.equal(a,b),'Non-deterministic inference'
    return {'status':'PASS','shape':list(a.shape),'repeatable':True,'labels':ck['labels'],'saved_metadata':ck['metadata'],'fictional_scores':[dict(zip(ck['labels'],[round(float(v),5) for v in row])) for row in a]}

def verify_audio():
    p=ROOT/'models/research/phase3_full_egemaps_research_only.joblib'
    assert hashlib.sha256(p.read_bytes()).hexdigest()==MODEL_SHA256,'Original audio checksum mismatch'
    import sklearn
    if sklearn.__version__!='1.6.1':
        return {'status':'BLOCKED','reason':f'Original artifact requires scikit-learn 1.6.1; installed {sklearn.__version__}. Use the pinned project environment. No model change made.'}
    import joblib
    data=joblib.load(p)
    assert len(data['features'])==88 and len(set(data['features']))==88
    # Synthetic numerical input only; no recording and no individual estimate displayed.
    out=data['model'].predict_proba(np.zeros((2,88)))
    assert out.shape==(2,2) and np.isfinite(out).all() and np.allclose(out.sum(1),1)
    return {'status':'PASS','feature_count':88,'synthetic_output_shape':list(out.shape),'note':'Numerical smoke test only; no predictive validation.'}

if __name__=='__main__':
    torch.set_num_threads(2)
    result={}
    for label,fn in [('text_cnn',verify_text),('audio_model',verify_audio)]:
        try: result[label]=fn()
        except Exception as exc: result[label]={'status':'FAIL','reason':str(exc)}
    print(json.dumps(result,indent=2))
    sys.exit(0 if all(v['status']=='PASS' for v in result.values()) else 1)
