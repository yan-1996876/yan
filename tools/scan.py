"""视频 ASR + 画面 OCR：本地 mp4 -> 时间轴字幕 + 关键帧文字。

用法:
  scan.py <mp4> [--model base|small|medium] [--every 6] [--max-sec N]

判据: 输出里既有 [ASR] 语音行, 也有 [OCR] 画面行, 都带秒数。
"""
import argparse, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OCR = HERE / "ocr.py"


def dur_of(mp4):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(mp4)], capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except Exception:
        return 0.0


def _wav_float32(mp4):
    """用 ffmpeg 转 16k 单声道 wav，再用 wave 读成 float32 数组（绕开 av 解码）。"""
    import wave
    import numpy as np
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "a.wav"
        r = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(mp4), "-vn",
                            "-ac", "1", "-ar", "16000", "-f", "wav", "-y", str(wav)],
                           capture_output=True)
        if not wav.exists():
            raise RuntimeError("ffmpeg 解码音频失败: " + r.stderr.decode("utf-8", "replace")[:300])
        with wave.open(str(wav), "rb") as w:
            data = w.readframes(w.getnframes())
    return np.frombuffer(data, dtype=np.int16).astype("float32") / 32768.0


DEFAULT_HOTWORDS = "大肥鱼,DSH,DeepSeek,记忆星图,艾宾浩斯遗忘曲线,拟人化,期限,记忆库,语义召回,向量,热词,表情包"


def asr(mp4, model, max_sec, hotwords=DEFAULT_HOTWORDS):
    from faster_whisper import WhisperModel
    m = WhisperModel(model, device="cpu", compute_type="int8")
    audio = _wav_float32(mp4)
    segs, _ = m.transcribe(audio, language="zh", vad_filter=True,
                           initial_prompt="以下是普通话视频的口语内容。",
                           hotwords=hotwords)
    rows = []
    for s in segs:
        if max_sec and s.start > max_sec:
            break
        rows.append((round(s.start, 1), s.text.strip()))
    return rows


def ocr_frames(mp4, every, max_sec):
    total = dur_of(mp4)
    end = min(total, max_sec) if max_sec else total
    rows = []
    t = 1.0
    with tempfile.TemporaryDirectory() as td:
        while t < end:
            png = Path(td) / f"f{int(t)}.png"
            r = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(t), "-i", str(mp4),
                                "-frames:v", "1", "-y", str(png)], capture_output=True)
            if png.exists():
                o = subprocess.run([sys.executable, str(OCR), str(png)], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace")
                txt = " / ".join([l for l in o.stdout.splitlines() if l.strip()][:4])
                if txt:
                    rows.append((round(t, 1), txt))
            t += every
    return rows


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("mp4")
    ap.add_argument("--model", default="base")
    ap.add_argument("--every", type=float, default=6.0)
    ap.add_argument("--max-sec", type=float, default=0)
    a = ap.parse_args()
    mp4 = Path(a.mp4)
    if not mp4.exists():
        print("no file", mp4); return 2
    print(f"# {mp4.name}  {dur_of(mp4):.0f}s")
    print("## 语音（ASR）")
    for t, txt in asr(mp4, a.model, a.max_sec):
        print(f"[{t:6.1f}s] [ASR] {txt}")
    print("## 画面（OCR）")
    for t, txt in ocr_frames(mp4, a.every, a.max_sec):
        print(f"[{t:6.1f}s] [OCR] {txt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
