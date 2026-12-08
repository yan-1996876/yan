# -*- coding: utf-8 -*-
"""把「语气」变成数字：Praat 的物理测量，不依赖任何云端服务。
用法: py.cmd tools/prosody.py <wav|mp3> [...]

输出每个文件的：音高中位数 / 音高范围 / 强度均值与起伏 / jitter / shimmer / 有声比例。
这些是「语气」的可测部分——不是情绪标签，是声音的物理事实。
"""
import sys, json
import numpy as np
import soundfile as sf
import parselmouth
from parselmouth.praat import call

def measure(path):
    y, sr = sf.read(path, dtype="float64")
    if y.ndim > 1:
        y = y.mean(axis=1)
    snd = parselmouth.Sound(y, sampling_frequency=sr)
    pitch = snd.to_pitch(time_step=0.01, pitch_floor=75, pitch_ceiling=600)
    f0 = pitch.selected_array["frequency"]
    f0v = f0[f0 > 0]
    inten = snd.to_intensity(minimum_pitch=75)
    iv = inten.values[0]
    iv = iv[np.isfinite(iv)]
    pp = call(snd, "To PointProcess (periodic, cc)", 75, 600)
    jitter = call(pp, "Get jitter (local)", 0, 0, 0.0001, 0.02, 1.3)
    shimmer = call([snd, pp], "Get shimmer (local)", 0, 0, 0.0001, 0.02, 1.3, 1.6)
    dur = snd.duration
    return {
        "file": path.split("/")[-1].split("\\")[-1],
        "dur_s": round(dur, 2),
        "f0_median_hz": round(float(np.median(f0v)), 1) if f0v.size else None,
        "f0_span_hz": round(float(np.percentile(f0v, 95) - np.percentile(f0v, 5)), 1) if f0v.size else None,
        "voiced_ratio": round(float(f0v.size) / max(len(f0), 1), 2),
        "intensity_db": round(float(np.mean(iv)), 1) if iv.size else None,
        "intensity_sd": round(float(np.std(iv)), 1) if iv.size else None,
        "jitter_pct": round(float(jitter) * 100, 2) if jitter == jitter else None,
        "shimmer_pct": round(float(shimmer) * 100, 2) if shimmer == shimmer else None,
    }

if __name__ == "__main__":
    for p in sys.argv[1:]:
        try:
            print(json.dumps(measure(p), ensure_ascii=False))
        except Exception as e:
            print(json.dumps({"file": p, "error": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
