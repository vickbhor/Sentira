"""AURA experimental text-pattern classifier.

This component recognizes patterns in an annotated *Reddit text* dataset, not
psychiatric disorders. Model is trained from random initial weights in the
bundled Kaggle notebook. A user-trained checkpoint can be bundled; the model is still an unvalidated research classifier.
"""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
import os
import re

LABELS = ['other', 'depression', 'anxiety', 'ptsd', 'ocd']
CHECKPOINT_NAME = 'aura_topic_cnn.pt'
MODEL_PATH = Path(os.getenv('SENTIRA_MODELS', str(Path(__file__).resolve().parents[1] / 'models'))) / 'text' / CHECKPOINT_NAME
MAX_WORDS = 180


def tokenize(text: str) -> list[str]:
    """Shared preprocessing with the Kaggle training notebook."""
    s = str(text or '').lower()
    s = re.sub(r'https?://\S+|www\.\S+', ' ', s)
    s = re.sub(r'u/[a-z0-9_-]+|r/[a-z0-9_-]+|@[a-z0-9_-]+', ' ', s)
    # Explicit disorder keywords are masked to reduce (not eliminate) dataset shortcuts.
    s = re.sub(r'\b(?:depression|depressed|depressive|anxiety|anxious|ptsd|ocd|'
               r'obsessive[ -]compulsive|post[ -]traumatic|bipolar)\b', ' labelterm ', s)
    return re.findall(r"[a-z]+(?:'[a-z]+)?", s)


def _path() -> Path:
    return Path(os.environ.get('AURA_TOPIC_MODEL_PATH', str(MODEL_PATH))).expanduser()


def status() -> dict:
    p = _path()
    return {'trained_weights_available': p.is_file(), 'checkpoint': CHECKPOINT_NAME,
            'possible_text_topics': LABELS,
            'output_type': 'experimental Reddit text category only, not a psychiatric diagnosis',
            'independent_clinical_validation': False}


def make_network(vocab_size: int, emb: int = 64, filters: int = 64, classes: int = 5):
    """A small random-initialized TextCNN; training and serving use identical layout."""
    import torch
    from torch import nn

    class TextCNN(nn.Module):
        def __init__(self):
            super().__init__()
            self.embedding = nn.Embedding(vocab_size, emb, padding_idx=0)
            self.convs = nn.ModuleList([nn.Conv1d(emb, filters, k) for k in (3, 4, 5)])
            self.dropout = nn.Dropout(0.30)
            self.fc = nn.Linear(filters * 3, classes)

        def forward(self, x):
            z = self.embedding(x).transpose(1, 2)
            pooled = [torch.relu(c(z)).amax(dim=2) for c in self.convs]
            return self.fc(self.dropout(torch.cat(pooled, dim=1)))

    return TextCNN()


def encode(text: str, vocab: dict[str, int], max_words: int = MAX_WORDS):
    ids = [vocab.get(w, 1) for w in tokenize(text)[:max_words]]
    return ids + [0] * (max_words - len(ids))


@lru_cache(maxsize=2)
def _load_checkpoint(path: str):
    import torch
    # Only use a model checkpoint you trained yourself; do not import arbitrary .pt files.
    data = torch.load(path, map_location='cpu', weights_only=True)
    if data.get('labels') != LABELS:
        raise ValueError('Model label order mismatch. Train with the bundled Kaggle notebook.')
    vocab = data['vocab']
    config = data['config']
    net = make_network(len(vocab), config['embedding_dim'], config['filters'], len(LABELS))
    net.load_state_dict(data['state_dict'])
    net.eval()
    return net, vocab, config


def infer(text: str) -> dict:
    p = _path()
    if not p.is_file():
        return {'status': 'not_trained', 'text_topic': None,
                'note': 'Scratch-trained topic model not installed. AURA conversation can still run.'}
    if len(tokenize(text)) < 12:
        return {'status': 'insufficient_text', 'text_topic': None,
                'note': 'Not enough English text to compare with the research corpus.'}
    try:
        import torch
        model, vocab, config = _load_checkpoint(str(p.resolve()))
        x = torch.tensor([encode(text, vocab, config.get('max_words', MAX_WORDS))], dtype=torch.long)
        with torch.inference_mode():
            probs = torch.softmax(model(x), dim=1)[0].tolist()
        inds = sorted(range(len(probs)), key=lambda i: probs[i], reverse=True)
        first, second = inds[:2]
        pr = {LABELS[i]: round(p, 3) for i, p in enumerate(probs)}
        # Conservative *demo* gate. Not a clinical probability or calibrated threshold.
        if probs[first] < 0.72 or probs[first] - probs[second] < 0.22:
            return {'status': 'no_clear_dataset_pattern', 'text_topic': None, 'probabilities': pr,
                    'note': 'The dataset pattern is not clear. No condition inferred.'}
        label = LABELS[first]
        return {'status': 'research_text_pattern', 'text_topic': label, 'probabilities': pr,
                'note': ('The text resembles a discussion category in a public social-media dataset. '
                         'This is not a diagnosis, clinical probability, or medical screening result.')}
    except (ValueError, KeyError, RuntimeError, ImportError, OSError, TypeError) as exc:
        return {'status': 'model_unavailable', 'text_topic': None,
                'note': 'Topic model failed to load; conversation can continue.',
                'error_type': type(exc).__name__}
