"""Explicit initial download of public base-model files; never uploads session data."""
import argparse
from pathlib import Path
from huggingface_hub import snapshot_download
ROOT=Path(__file__).resolve().parents[1]
SPECS={'whisper':'openai/whisper-base','qwen':'Qwen/Qwen2.5-1.5B-Instruct'}
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--model',choices=['whisper','qwen','both'],default='both')
parser.add_argument('--models-dir',type=Path,default=ROOT/'models')
args=parser.parse_args()
for kind,repo in SPECS.items():
    if args.model not in (kind,'both'):continue
    dest=args.models_dir/kind/'base'
    snapshot_download(repo_id=repo,local_dir=str(dest),allow_patterns=['*.json','*.txt','*.safetensors','*.safetensors.index.json','*.model','*.tiktoken','*.jinja'])
    print(f'{kind}: base files downloaded to {dest}')
