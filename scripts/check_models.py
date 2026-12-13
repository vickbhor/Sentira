"""Explicit, non-personal local model smoke tests; no training data used."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
import runtime, aura_topic_model
import argparse
p=argparse.ArgumentParser();p.add_argument('--model',choices=['all','whisper','qwen','text'],default='all');a=p.parse_args()
if a.model in ('all','text'):
    res=aura_topic_model.infer('The university library opens in the morning and students read books and prepare notes for class.')
    assert res['status'] in ('research_text_pattern','no_clear_dataset_pattern'),res['status']
    print('Text CNN: forward PASS')
if a.model in ('all','whisper'):
    import numpy as np, torch
    proc,net=runtime.whisper()
    f=proc.feature_extractor(np.zeros(16000,dtype=np.float32),sampling_rate=16000,return_attention_mask=True,return_tensors='pt')
    with torch.inference_mode():
        output=net(input_features=f.input_features.to(net.device),decoder_input_ids=torch.tensor([[net.config.decoder_start_token_id]],device=net.device))
    assert torch.isfinite(output.logits).all()
    print('Whisper Base + trained LoRA: load and finite forward PASS')
    runtime.whisper.cache_clear()
    del proc,net,output
    if torch.cuda.is_available():torch.cuda.empty_cache()
if a.model in ('all','qwen'):
    text=runtime.generate([], 'What is a good way to organize my study notes?')
    assert text.strip()
    print('Qwen Instruct via Ollama: generation PASS (response quality not assessed)')
