"""Per-voice-turn acoustic features from AURA's eGeMAPS feature family.
Designed for technical research only, not emotion recognition or diagnosis.
Never feeds the historical DAIC-WOZ classifier on a brief utterance.
"""
from __future__ import annotations
import math
from typing import Any
from research_core import decode_audio_bytes, quality_summary, speech_segments
from integration_core import build_audio_context


def acoustic_context(raw: bytes, filename: str) -> dict[str, Any]:
    from pathlib import Path
    y=decode_audio_bytes(raw,Path(filename or 'voice.webm').suffix.lower())
    q=quality_summary(y)
    spans=speech_segments(y)
    seconds=round(sum((b-a)/16000 for a,b in spans),2)
    quality=build_audio_context({'recording':q,'speech_activity':{'detected_s':seconds}})
    result={'kind':'live_audio_context','recording':quality['recording'],
            'acoustic_features':{'status':'not_available','feature_family':'eGeMAPSv02'},
            'mental_health_inference':None,
            'note':'Acoustic signal analysis, not psychiatric or emotional-state detection. Single short voice turns differ from the DAIC-WOZ full-session protocol.'}
    rr=result['recording'];d,sp=rr.get('duration_s'),rr.get('speech_activity_s')
    rr['pause_ratio_percent']=round(100*max(0.0,1-sp/d),1) if d and sp is not None else None
    if len(y)/16000 < .6 or len(y)/16000>120:
        result['acoustic_features']['reason']='Recording length outside live feature extraction range.'
        return result
    try:
        import opensmile
        # Same feature family as the preserved research model, different segmentation/aggregation.
        smile=opensmile.Smile(feature_set=opensmile.FeatureSet.eGeMAPSv02,
                            feature_level=opensmile.FeatureLevel.Functionals)
        frame=smile.process_signal(y,16000)
        if frame.empty:raise ValueError('No features extracted')
        values=frame.iloc[0].to_dict()
        subset={}
        lookup={
          'pitch_semitones_mean':'F0semitoneFrom27.5Hz_sma3nz_amean',
          'pitch_semitones_variability':'F0semitoneFrom27.5Hz_sma3nz_stddevNorm',
          'loudness_egemaps_mean':'loudness_sma3_amean',
          'jitter_mean':'jitterLocal_sma3nz_amean',
          'shimmer_mean':'shimmerLocaldB_sma3nz_amean',
          'hnr_db_mean':'HNRdBACF_sma3nz_amean',
          'spectral_slope_0_500':'slopeV0-500_sma3nz_amean'
        }
        for key,name in lookup.items():
            v=values.get(name)
            try:
                f=float(v)
                if math.isfinite(f):subset[key]=round(f,4)
            except (TypeError,ValueError,OverflowError):pass
        result['acoustic_features']={'status':'extracted','feature_family':'eGeMAPSv02',
                   'extracted_feature_count':len(values),'technical_subset':subset,
                   'warning':'Acoustics cannot identify fear, discomfort, mood, or psychiatric disorders.'}
    except (ValueError,ImportError,RuntimeError) as exc:
        # Audio quality remains usable even if short-utterance eGeMAPS cannot be extracted.
        result['acoustic_features']['reason']='Short recording or eGeMAPS extractor unavailable.'
    return result
