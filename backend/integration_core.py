"""Safe, structured handoff between AURA audio quality analysis and a chatbot.

This deliberately excludes research-classifier scores, labels, estimates of
mental health state, and raw uploaded audio.
"""
from __future__ import annotations
from math import isfinite
from typing import Any


def _number(value: Any, decimals: int = 2) -> float | None:
    try:
        n = float(value)
        return round(n, decimals) if isfinite(n) else None
    except (TypeError, ValueError, OverflowError):
        return None


def build_audio_context(analysis: dict) -> dict:
    """Produce a minimal, non-clinical context object from a local analysis.

    Input may contain experimental model outputs; these are ALWAYS discarded.
    A chatbot should only use this to explain recording quality, not to infer
    psychological status or offer individual screening.
    """
    rec = analysis.get('recording') or {}
    speech = analysis.get('speech_activity') or {}
    duration = _number(rec.get('duration_s'))
    speech_s = _number(speech.get('detected_s'))
    loudness = _number(rec.get('rms_dbfs'))
    clip_fraction = _number(rec.get('clip_fraction'), 6)
    rate = _number(rec.get('sample_rate_hz'), 0)
    flags = []
    if rec.get('has_extreme_clipping') is True or (clip_fraction is not None and clip_fraction > .005):
        flags.append('clipping_detected')
    if rec.get('is_extremely_quiet') is True or (loudness is not None and loudness < -50.46):
        flags.append('very_quiet_recording')
    if speech_s is not None and speech_s < 5:
        flags.append('little_speech_activity_detected')
    if duration is not None and duration > 1800:
        flags.append('recording_too_long_for_local_analysis')
    return {
        'schema_version': '1.0',
        'kind': 'audio_quality_context',
        'module': 'AURA Audio Research Module',
        'recording': {
            'duration_s': duration,
            'speech_activity_s': speech_s,
            'loudness_rms_dbfs': loudness,
            'clipping_percent': round(clip_fraction * 100, 3) if clip_fraction is not None else None,
            'decoded_sample_rate_hz': int(rate) if rate is not None else None,
            'quality_flags': flags,
        },
        'model_output_included': False,
        'medical_inference_included': False,
        'note': ('These are engineering measurements of the sound signal, not a mental-health '
                 'assessment. Speech detection does not establish speaker identity. '
                 'No audio or individual research-classifier score is shared with the chatbot.'),
    }
