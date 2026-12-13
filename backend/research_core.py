"""AURA Lab research-only quality and gated audio feature extraction.

No diagnosis. Historical DAIC-WOZ CV cannot validate new microphone recordings.
"""
from __future__ import annotations

import hashlib
import io
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

MODEL_SHA256 = 'b6ec392a55ee9178aad1e904e05f6e8c9463e45a229e483856ce9ec1bf779054'
SAMPLE_RATE = 16000
MAX_AUDIO_BYTES = 60 * 1024 * 1024
MAX_DURATION_S = 30 * 60
EXPERIMENTAL_MIN_SPEECH_S = 300.0  # engineering guard only, not a validated clinical threshold


def decode_audio_bytes(contents: bytes, suffix: str = '.wav') -> np.ndarray:
    """FFmpeg container/codec decode; temporary input is securely removed afterward."""
    if not contents or len(contents) > MAX_AUDIO_BYTES:
        raise ValueError('Audio is empty or exceeds 60 MB.')
    if suffix.lower() not in {'.wav', '.flac', '.ogg', '.webm', '.mp3', '.m4a', '.mp4'}:
        raise ValueError('Supported formats: WAV, FLAC, OGG, WebM, MP3, M4A, MP4.')
    # Fast path for browser WAV. SoundFile + polyphase resampling avoids launching
    # FFmpeg for every microphone turn. Untrusted/non-WAV files still use FFmpeg.
    if suffix.lower() == '.wav':
        try:
            import soundfile as sf
            from scipy.signal import resample_poly
            from math import gcd
            with sf.SoundFile(io.BytesIO(contents)) as handle:
                sr = int(handle.samplerate)
                if sr < 8000 or sr > 192000 or handle.frames > sr * (MAX_DURATION_S + 1):
                    raise ValueError('Unsupported sample rate or recording duration.')
                audio = handle.read(dtype='float32', always_2d=True)
            if audio.shape[1] > 2 or audio.shape[0] < 1:
                raise ValueError('Unsupported audio channels.')
            mono = audio.mean(axis=1)
            if sr != SAMPLE_RATE:
                div = gcd(sr, SAMPLE_RATE)
                mono = resample_poly(mono, SAMPLE_RATE // div, sr // div).astype(np.float32)
            if not len(mono) or len(mono) > MAX_DURATION_S * SAMPLE_RATE or not np.isfinite(mono).all():
                raise ValueError('Invalid WAV recording.')
            return np.clip(mono, -1., 1.)
        except (ImportError, OSError, RuntimeError):
            pass  # decoder remains compatible with other valid WAV codecs
    with tempfile.TemporaryDirectory(prefix='auralab_') as tmp:
        p = Path(tmp) / ('recording' + suffix.lower())
        p.write_bytes(contents)
        cmd = ['ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-y',
               '-i', str(p), '-vn', '-ac', '1', '-ar', str(SAMPLE_RATE),
               '-t', str(MAX_DURATION_S + 1), '-f', 'f32le', 'pipe:1']
        try:
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  timeout=70, check=False)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise ValueError('Audio decoder unavailable or timed out.') from e
        if proc.returncode != 0:
            # Avoid showing the temporary filename or untrusted decoder stderr to users.
            raise ValueError('FFmpeg rejected the recorded audio. AURA now records WAV in supported browsers. '
                             'Refresh the page (Ctrl+Shift+R), allow microphone access and try again. '
                             'If it continues, run ffmpeg -version in Windows Terminal.')
        a = np.frombuffer(proc.stdout, dtype='<f4').copy()
        if not len(a) or len(a) > (MAX_DURATION_S * SAMPLE_RATE):
            raise ValueError('Audio has invalid length or exceeds 30 minutes.')
        if not np.isfinite(a).all():
            raise ValueError('Audio contains non-finite samples.')
        return np.clip(a, -1.0, 1.0)


def quality_summary(y: np.ndarray, fs: int = SAMPLE_RATE) -> dict[str, Any]:
    y = np.asarray(y, dtype=np.float32)
    if y.ndim != 1 or not len(y) or not np.isfinite(y).all():
        raise ValueError('Expected finite mono audio.')
    abs_y = np.abs(y)
    rms = float(np.sqrt(np.mean(y.astype(np.float64)**2)))
    clipping = float(np.mean(abs_y >= .995))
    peak = float(np.max(abs_y))
    near_silent = float(np.mean(abs_y < .0001))
    duration = len(y) / fs
    return {
        'duration_s': round(duration, 3),
        'sample_rate_hz': int(fs),
        'rms_dbfs': round(20*np.log10(max(rms, 1e-10)), 2),
        'peak': round(peak, 5),
        'clip_fraction': round(clipping, 6),
        'near_silent_fraction': round(near_silent, 4),
        'has_extreme_clipping': bool(clipping > .005),
        'is_extremely_quiet': bool(rms < .003),
    }


def speech_segments(y: np.ndarray, fs: int = SAMPLE_RATE) -> list[tuple[int,int]]:
    """Speech activity detection, NOT speaker diarization or DAIC-WOZ transcript parity."""
    import webrtcvad
    if fs != 16000:
        raise ValueError('VAD requires 16 kHz mono audio.')
    vad = webrtcvad.Vad(2)
    frame = int(.03 * fs)
    # VAD uses 16-bit PCM and accepts frame lengths 10, 20 or 30 ms.
    pcm = (np.clip(y, -1., 1.) * 32767).astype('<i2')
    decisions = []
    for start in range(0, len(y) - frame + 1, frame):
        decisions.append(vad.is_speech(pcm[start:start+frame].tobytes(), fs))
    if not decisions:
        return []
    # bridge short gaps of <= 300ms; not the original transcript algorithm
    pad_frames = 10
    d = np.array(decisions, dtype=bool)
    if d.any():
        # conservative dilation + erosion approximates close for sub-300ms gaps
        hits = np.flatnonzero(d)
        for left, right in zip(hits[:-1], hits[1:]):
            if 1 < right-left <= pad_frames: d[left:right+1] = True
    runs = []; begin = None
    for j, on in enumerate(list(d) + [False]):
        if on and begin is None: begin = j
        if not on and begin is not None:
            a = max(0, begin*frame - int(.10*fs))
            b = min(len(y), j*frame + int(.10*fs))
            if (b-a)/fs >= .4:
                # cap long pieces for openSMILE functionals
                while (b-a)/fs > 15.0:
                    runs.append((a, a + 15*fs)); a += 15*fs
                if b-a >= .4*fs: runs.append((a, b))
            begin = None
    return runs


def quality_gate(q: dict, speech_s: float, speaker_confirmed: bool, allow_experimental: bool) -> dict:
    """Conservative engineering rule. Passing does NOT establish predictive validity."""
    reasons = []
    if not allow_experimental: reasons.append('Experimental scoring is disabled by server configuration.')
    if not speaker_confirmed: reasons.append('Single-speaker / participant-only speech not confirmed.')
    if speech_s < EXPERIMENTAL_MIN_SPEECH_S: reasons.append('Less than 300 s detected speech; minimum is an engineering guard, not validated.')
    if q['has_extreme_clipping']: reasons.append('Excessive clipping detected.')
    if q['is_extremely_quiet']: reasons.append('Recording too quiet to evaluate.')
    return {'score_allowed': len(reasons) == 0, 'reasons': reasons}


def finite_duration_weighted_average(x: np.ndarray, seconds: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=float); w=np.asarray(seconds, dtype=float)
    if x.ndim != 2 or x.shape[0] != len(w) or len(x) < 1 or x.shape[1] != 88:
        raise ValueError('Expected n × 88 acoustic feature rows and n positive durations.')
    if not np.isfinite(w).all() or np.any(w<=0):raise ValueError('Invalid durations.')
    good=np.isfinite(x)
    den=np.sum(good*w[:,None],axis=0)
    return np.divide(np.sum(np.where(good,x,0)*w[:,None],axis=0),den,
                     out=np.full(88,np.nan),where=den>0)


def multi_window_score(model, feat_rows: np.ndarray, durations: np.ndarray,
                       trials: int = 5, window_s: float = 60.0, seed: int = 42) -> dict:
    """Exploratory five-bag average, using windows sampled from many utterances.

    These bags may overlap. It is NOT five independent recordings.
    """
    w=np.asarray(durations,float); x=np.asarray(feat_rows,float)
    if w.sum() < EXPERIMENTAL_MIN_SPEECH_S or len(w) < 5:
        raise ValueError('Not enough detected speech to compute a multi-window score.')
    rng=np.random.default_rng(seed)
    all_scores=[]
    for i in range(trials):
        if i==0: order=np.arange(len(w))
        else: order=rng.permutation(len(w))
        chosen=[];total=0
        for j in order:
            chosen.append(j);total+=w[j]
            if total>=window_s: break
        if total < window_s*.8: continue
        v=finite_duration_weighted_average(x[chosen],w[chosen])
        val=float(model.predict_proba(v.reshape(1,-1))[0,1])
        all_scores.append(val)
    if len(all_scores)<trials: raise ValueError('Insufficient valid bags.')
    a=np.asarray(all_scores)
    return {'scores': a.tolist(), 'mean':float(a.mean()),
            'std':float(a.std(ddof=1)), 'range':float(np.ptp(a))}


def compute_egemaps(y: np.ndarray, intervals: list[tuple[int,int]], fs: int, expected_features: list[str]):
    """Research-only VAD-to-eGeMAPS path. NOT equivalent to transcript-selected interview speech."""
    import opensmile
    import pandas as pd
    s=opensmile.Smile(feature_set=opensmile.FeatureSet.eGeMAPSv02,
                      feature_level=opensmile.FeatureLevel.Functionals)
    lld=opensmile.Smile(feature_set=opensmile.FeatureSet.eGeMAPSv02,
                        feature_level=opensmile.FeatureLevel.LowLevelDescriptors)
    names=[c.replace('egemaps_utt_durmean__','',1) for c in expected_features]
    if len(names)!=88 or len(set(names))!=88 or not set(names)<=set(s.feature_names):
        raise ValueError('Frozen 88-feature schema does not match openSMILE version.')
    f0=next((c for c in lld.feature_names if c.startswith('F0semitoneFrom27.5Hz') and 'sma3nz' in c),None)
    if not f0: raise ValueError('Missing F0 descriptor in openSMILE version.')
    rows=[]; seconds=[]; skipped={'too_short':0,'no_f0':0,'feature_error':0}
    for a,b in intervals:
        chunk=y[a:b].astype('float32')
        if len(chunk)<800:
            skipped['too_short']+=1;continue
        try:
            ll=lld.process_signal(chunk,sampling_rate=fs)
            if int((pd.to_numeric(ll[f0],errors='coerce').to_numpy(float)>0).sum())==0:
                skipped['no_f0']+=1;continue
            f=s.process_signal(chunk,sampling_rate=fs)
            v=pd.to_numeric(f.iloc[0].reindex(names),errors='coerce').to_numpy(dtype=float)
            if np.isfinite(v).sum()<50:
                skipped['feature_error']+=1;continue
        except Exception:
            skipped['feature_error']+=1;continue
        rows.append(v);seconds.append((b-a)/fs)
    if not rows: return None,None,skipped
    return np.stack(rows),np.array(seconds),skipped
