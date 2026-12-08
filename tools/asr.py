#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Offline speech-to-text for a video/audio file, using SenseVoice (sherpa-onnx).

Usage:
  python asr.py <media>              # print transcript
  python asr.py <media> --json       # chunks + text as JSON
  python asr.py <media> --lang auto  # zh (default) / en / ja / ko / auto

Notes:
  - Audio is extracted with ffmpeg to 16 kHz mono.
  - Long audio is cut into 20 s windows (0.3 s overlap) and stitched, because
    SenseVoice ONNX is a non-streaming model.
  - SenseVoice emits emotion/event tags in <>; they are stripped by default.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import wave

import numpy as np
import sherpa_onnx

MODEL_DIR = r"C:\Users\Administrator\.dsh\speech-to-text\sensevoice\models\sensevoice-onnx"
MODEL = os.path.join(MODEL_DIR, "model.int8.onnx")
TOKENS = os.path.join(MODEL_DIR, "tokens.txt")
FFMPEG = r"C:\Users\Administrator\.ai-manager\bin\ffmpeg.exe"

TAG_RE = re.compile(r"<\|[^|]*\|>|<[^>]{1,20}>")


def extract_audio(src: str, dst: str) -> None:
    cmd = [FFMPEG, "-y", "-v", "error", "-i", src,
           "-vn", "-ac", "1", "-ar", "16000", "-f", "wav", dst]
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode != 0 or not os.path.exists(dst):
        raise SystemExit("ffmpeg failed: " + p.stderr.decode("utf-8", "replace")[:400])


def read_wav(path: str):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        n = w.getnframes()
        raw = w.readframes(n)
    a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return a, sr


def build_recognizer(lang: str):
    return sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=MODEL, tokens=TOKENS, num_threads=2,
        use_itn=True, debug=False, language=lang,
    )


def merge(prev: str, nxt: str) -> str:
    """Drop the duplicated head of `nxt` caused by the overlap window."""
    for k in range(min(len(prev), len(nxt)), 3, -1):
        if prev[-k:] == nxt[:k]:
            return prev + nxt[k:]
    return prev + nxt


def transcribe(samples: np.ndarray, sr: int, rec, chunk_s: float = 20.0,
               overlap_s: float = 0.3):
    step = int(chunk_s * sr)
    hop = int((chunk_s - overlap_s) * sr)
    out, texts = [], ""
    i = 0
    while i < len(samples):
        seg = samples[i:i + step]
        if len(seg) < int(0.3 * sr):
            break
        s = rec.create_stream()
        s.accept_waveform(sr, seg)
        rec.decode_stream(s)
        t = TAG_RE.sub("", s.result.text).strip()
        out.append({"start": round(i / sr, 2), "text": t})
        if t:
            texts = merge(texts, t) if texts else t
        i += hop
    return texts, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("media")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--lang", default="zh", choices=["zh", "en", "ja", "ko", "auto"])
    ap.add_argument("--chunk", type=float, default=20.0)
    ap.add_argument("--keep-tags", action="store_true")
    args = ap.parse_args()

    if not os.path.exists(args.media):
        raise SystemExit("no such file: " + args.media)

    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp.close()
    try:
        extract_audio(args.media, tmp.name)
        samples, sr = read_wav(tmp.name)
        rec = build_recognizer(args.lang)
        text, chunks = transcribe(samples, sr, rec, chunk_s=args.chunk)
        if args.keep_tags:
            pass
        if args.json:
            print(json.dumps({"media": args.media, "seconds": round(len(samples) / sr, 2),
                              "text": text, "chunks": chunks},
                             ensure_ascii=False, indent=2))
        else:
            print(text if text else "（没有识别到语音）")
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
