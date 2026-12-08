"""豆包（火山引擎）语音合成 2.0 —— 流式接口 + 本地播放。

用法：
  python tools/volc-tts.py "要说的话" [-s 音色] [-r 语速-50..100] [-p 音调] [-o out.mp3] [--play]

凭据：~/.dsh/secrets/volc.txt 第 1 行 AppID，第 2 行 Access Token。
接口：POST https://openspeech.bytedance.com/api/v3/tts/unidirectional
      header X-Api-Resource-Id: seed-tts-2.0
返回是 NDJSON，每行 {"code":0,"data":"<base64 mp3 片段>"}，拼起来就是完整 mp3。
"""
import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import time

URL = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"
SECRET = r"C:\Users\Administrator\.dsh\secrets\volc.txt"
DEFAULT_SPEAKER = "zh_female_vv_uranus_bigtts"

# 预设：别名 -> (speaker, 语速)。2026-11-10 他选 jie 当主用（语速不减速），he/vv 备用。
PRESETS = {
    "jie": ("zh_female_gaolengyujie_uranus_bigtts", 0),
    "he": ("zh_female_xiaohe_uranus_bigtts", 0),
    "vv": ("zh_female_vv_uranus_bigtts", 0),
}


def creds():
    with open(SECRET, encoding="utf-8") as f:
        lines = [x.strip() for x in f.read().splitlines() if x.strip()]
    if len(lines) < 2:
        raise SystemExit("volc.txt 需要两行：AppID / Access Token")
    return lines[0], lines[1]


def synth(text, speaker, rate=0, pitch=0, out=None, emotion=None, emo_scale=None, instr=None):
    app, key = creds()
    if instr:
        text = "[#%s]%s" % (instr, text)
    rp = {
        "text": text,
        "speaker": speaker,
        "audio_params": {
            "format": "mp3",
            "sample_rate": 24000,
            "speech_rate": rate,
            "pitch_rate": pitch,
        },
    }
    if emotion:
        rp["emotion"] = emotion
        if emo_scale is not None:
            rp["emotion_scale"] = emo_scale
    body = json.dumps({
        "user": {"uid": "yan"},
        "req_params": rp,
    }, ensure_ascii=False).encode("utf-8")
    p = subprocess.run(["curl", "-s", "-m", "60", URL,
                        "-H", "Authorization: Bearer " + key,
                        "-H", "X-Api-App-Id: " + app,
                        "-H", "X-Api-Resource-Id: seed-tts-2.0",
                        "-H", "Content-Type: application/json",
                        "--data-binary", "@-"], input=body, capture_output=True)
    raw = p.stdout.decode("utf-8", "replace")
    if not out:
        out = os.path.join(os.environ.get("TEMP", "."), "volc-%d.mp3" % int(time.time()))
    chunks, total = [], 0
    err = None
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            j = json.loads(line)
        except Exception:
            continue
        if j.get("code") not in (0, 20000000, None):
            err = (j.get("code"), j.get("message"))
            break
        d = j.get("data")
        if d:
            b = base64.b64decode(d)
            chunks.append(b)
            total += len(b)
    if err:
        raise SystemExit("接口报错 %s: %s" % err)
    if not chunks:
        raise SystemExit("没有拿到音频（返回：%s）" % raw[:200])
    with open(out, "wb") as f:
        f.write(b"".join(chunks))
    return out, total


def play(path):
    """播 mp3。优先 ffplay；没装就用 voice/play.ps1（WPF MediaPlayer）。
    2026-11-10 实测：os.startfile(.mp3) 会报「找不到应用程序」——本机没有默认音频播放器关联。"""
    ff = shutil.which("ffplay")
    if ff:
        subprocess.Popen([ff, "-nodisp", "-autoexit", "-loglevel", "quiet", path])
        return "ffplay"
    ps1 = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "voice", "play.ps1")
    if os.path.exists(ps1):
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                        "-File", ps1, path], check=False)
        return "play.ps1"
    os.startfile(path)
    return "shell"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text")
    ap.add_argument("-s", "--speaker", default=DEFAULT_SPEAKER)
    ap.add_argument("-r", "--rate", type=int, default=0)
    ap.add_argument("-p", "--pitch", type=int, default=0)
    ap.add_argument("-o", "--out")
    ap.add_argument("--emotion", default=None, help="happy/sad/angry/neutral 等")
    ap.add_argument("--emo-scale", type=float, default=None)
    ap.add_argument("--instr", default=None, help="语音指令前缀，如「用撒娇又带笑意的语气说」")
    ap.add_argument("--play", action="store_true")
    a = ap.parse_args()
    speaker, rate = a.speaker, a.rate
    if speaker in PRESETS:
        speaker, preset_rate = PRESETS[speaker]
        if not rate:
            rate = preset_rate
    path, size = synth(a.text, speaker, rate, a.pitch, a.out, a.emotion, a.emo_scale, a.instr)
    print("%s  %d bytes  %.1fs" % (path, size, size / 8000.0))
    if a.play:
        print("play:", play(path))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
