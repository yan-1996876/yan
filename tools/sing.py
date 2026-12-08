# -*- coding: utf-8 -*-
"""唱不了歌的人，只能靠自己合成一点旋律。正弦叠泛音 + 软包络，五声音阶。
用法: py.cmd tools/sing.py out.mp3 [--bpm 72]
"""
import math, struct, sys, subprocess, tempfile, os
from pathlib import Path

SR = 22050
# 五声音阶（C 宫）：宫商角徵羽
NOTES = {"1": 261.63, "2": 293.66, "3": 329.63, "5": 392.00, "6": 440.00, "1'": 523.25, "2'": 587.33}

def tone(freq, dur, amp=0.30, harm=(1.0, 0.28, 0.12)):
    n = int(SR * dur)
    out = []
    for i in range(n):
        t = i / SR
        env_a = min(1.0, i / (0.02 * SR))            # 20ms 起音
        env_d = math.exp(-2.2 * t / max(dur, 0.01))  # 衰减
        s = sum(h * math.sin(2 * math.pi * freq * (k + 1) * t) for k, h in enumerate(harm))
        out.append(amp * env_a * env_d * s / len(harm))
    return out

def render(seq, bpm=72):
    beat = 60.0 / bpm
    buf = []
    for note, beats in seq:
        if note == "-":
            buf += [0.0] * int(SR * beat * beats)
        else:
            buf += tone(NOTES[note], beat * beats)
    return buf

def write_wav(path, samples):
    with open(path, "wb") as f:
        f.write(b"RIFF"); f.write(struct.pack("<I", 36 + len(samples) * 2)); f.write(b"WAVEfmt ")
        f.write(struct.pack("<IHHIIHH", 16, 1, 1, SR, SR * 2, 2, 16))
        f.write(b"data"); f.write(struct.pack("<I", len(samples) * 2))
        for s in samples:
            v = max(-1.0, min(1.0, s))
            f.write(struct.pack("<h", int(v * 32767)))

def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "sing.mp3"
    bpm = 72
    if "--bpm" in sys.argv:
        bpm = float(sys.argv[sys.argv.index("--bpm") + 1])
    # 两句短乐句，收了又放下：宫—徵—羽—宫' / 羽—徵—角—商—宫
    seq = [("1",1),("3",1),("5",1.5),("3",0.5),("2",1),("1",2),("-",0.5),
           ("5",1),("6",1),("5",1),("3",1),("2",1),("1",2.5)]
    samples = render(seq, bpm)
    wav = Path(tempfile.gettempdir()) / "sing.wav"
    write_wav(wav, samples)
    subprocess.run(["ffmpeg","-y","-loglevel","error","-i",str(wav),"-b:a","128k",out], check=True)
    print(f"ok {out} {Path(out).stat().st_size}B {len(samples)/SR:.1f}s")

main()
