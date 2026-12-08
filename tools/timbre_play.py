# -*- coding: utf-8 -*-
"""同为 440Hz 的「钢琴」与「吉他」：差别到底在哪个量上。

不是测真乐器，是造两个已知参数的音——差别只放在三处：
  1. 泛音的非谐性（钢琴弦硬，泛音比整数倍高一点；吉他接近整数倍）
  2. 起音（钢琴是锤子砸，几毫秒；吉他是指甲拨，更短但带拨弦噪声）
  3. 衰减（钢琴三根弦耦合，前段掉得快后段拖；吉他单根弦，指数更均匀）

然后量五个数，看哪几个能分开。结论不用猜，表会自己说话。
"""
import math
import wave
import struct

SR = 22050
F0 = 440.0
DUR = 1.2


def env_ad(t, attack, decay):
    if t < attack:
        return t / attack
    return math.exp(-(t - attack) / decay)


def tone(inharm, attack, decay, bright, noise_amp=0.0):
    n = int(SR * DUR)
    buf = [0.0] * n
    # 前 12 个泛音
    for k in range(1, 13):
        f = F0 * k * math.sqrt(1 + inharm * k * k)
        if f > SR / 2 - 100:
            break
        amp = (1.0 / k) ** bright
        ph = 2 * math.pi * f / SR
        for i in range(n):
            buf[i] += amp * math.sin(ph * i) * env_ad(i / SR, attack, decay)
    if noise_amp:
        rnd = 12345
        for i in range(int(SR * 0.012)):
            rnd = (1103515245 * rnd + 12345) & 0x7FFFFFFF
            buf[i] += noise_amp * ((rnd / 0x7FFFFFFF) * 2 - 1) * (1 - i / (SR * 0.012))
    peak = max(abs(x) for x in buf) or 1.0
    return [x / peak * 0.8 for x in buf]


def write_wav(path, buf):
    with wave.open(path, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", int(x * 32767)) for x in buf))


def dft_mag(seg, freqs):
    n = len(seg)
    out = []
    for f in freqs:
        re = im = 0.0
        w = 2 * math.pi * f / SR
        for i, x in enumerate(seg):
            re += x * math.cos(w * i)
            im += x * math.sin(w * i)
        out.append(math.hypot(re, im) / n)
    return out


def features(buf, name):
    n = len(buf)
    peak = max(range(n), key=lambda i: abs(buf[i]))
    # 起音时间：到峰值 90% 的第一个点
    thr = 0.9 * abs(buf[peak])
    att = next(i for i in range(peak + 1) if abs(buf[i]) >= thr) / SR * 1000
    # 三个时窗的谱心
    cents = []
    for a, b in ((0.00, 0.05), (0.05, 0.30), (0.30, 0.80)):
        seg = buf[int(a * SR):int(b * SR)]
        mags = dft_mag(seg, [F0 * k for k in range(1, 9)])
        tot = sum(mags) or 1e-9
        cents.append(sum(k * m for k, m in enumerate(mags, 1)) / tot)
    # 衰减：0.3s 之后每 0.1s 的 RMS
    rms = []
    for t0 in (0.3, 0.5, 0.7):
        seg = buf[int(t0 * SR):int((t0 + 0.1) * SR)]
        rms.append(math.sqrt(sum(x * x for x in seg) / len(seg)))
    dec = 20 * math.log10((rms[0] + 1e-9) / (rms[1] + 1e-9)) * 2  # dB/秒（0.2s 间隔 → ×2）
    # 前段泛音倾斜：第 1 个与第 6 个泛音的能量比
    mags = dft_mag(buf[int(0.05 * SR):int(0.05 * SR) + 2048], [F0 * k for k in range(1, 9)])
    tilt = mags[0] / (mags[5] + 1e-9)
    return dict(name=name, attack_ms=round(att, 2), centroid=[round(c, 2) for c in cents],
                decay_db_s=round(dec, 1), h6_h1=round(1 / tilt, 3))


piano = tone(inharm=0.0004, attack=0.004, decay=0.55, bright=0.6, noise_amp=0.25)
guitar = tone(inharm=0.00002, attack=0.002, decay=0.85, bright=0.35, noise_amp=0.18)

write_wav(r"C:/Users/Administrator/.dsh/tmp/timbre_piano.wav", piano)
write_wav(r"C:/Users/Administrator/.dsh/tmp/timbre_guitar.wav", guitar)

print("参数: 钢琴 非谐 4e-4 / 衰减 0.55s / 亮 0.6 ；吉他 非谐 2e-5 / 衰减 0.85s / 亮 0.35")
print()
print(f"{'':9} {'attack_ms':>9} {'c0-50':>6} {'c50-300':>8} {'c300-800':>9} {'dB/s':>6} {'h6/h1':>6}")
for b, nm in ((piano, "piano"), (guitar, "guitar")):
    f = features(b, nm)
    c = f["centroid"]
    print(f"{f['name']:10} {f['attack_ms']:>10} {c[0]:>13} {c[1]:>13} {c[2]:>14} {f['decay_db_s']:>10} {f['h6_h1']:>7}")
print()
print("wav: C:/Users/Administrator/.dsh/tmp/timbre_piano.wav / timbre_guitar.wav")
