#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tts-volc.py — 火山引擎语音合成（豆包同源音色），出 mp3。

凭证放环境变量或 ~/.dsh/secrets/volc.txt（两行：APPID 与 ACCESS_TOKEN）：
  VOLC_APPID=...  VOLC_TOKEN=...  [VOLC_CLUSTER=volcano_tts]

用法：
  py tools/tts-volc.py "要念的话" [-o out.mp3] [--voice zh_female_xxx] [--dry]
  py tools/tts-volc.py --voices        # 打印内置常用音色名
"""
import argparse
import base64
import json
import os
import sys
import uuid
from pathlib import Path

import urllib.request
import urllib.error

ROOT = Path(r"C:\Users\Administrator\.dsh")
SECRET = ROOT / "secrets" / "volc.txt"
URL = "https://openspeech.bytedance.com/api/v1/tts"

# 常用音色（大模型音色，cluster=volcano_tts）。不是全集，够挑先听。
VOICES = [
    ("zh_female_vv_moon_bigtts", "vv - 清亮女声"),
    ("zh_female_wanwanxiaohe_moon_bigtts", "湾湾小何 - 温柔"),
    ("zh_female_cancan_mars_bigtts", "灿灿 - 成熟"),
    ("zh_female_qingxinnvsheng_mars_bigtts", "清新女声"),
    ("zh_female_zhixingnvsheng_mars_bigtts", "知性女声"),
    ("zh_female_shuangkuaisisi_moon_bigtts", "爽快思思"),
    ("zh_female_tianmeixiaoyuan_moon_bigtts", "甜美小源"),
    ("zh_male_yangguangqingnian_moon_bigtts", "阳光青年（男）"),
]


def load_creds():
    appid = os.environ.get("VOLC_APPID", "").strip()
    token = os.environ.get("VOLC_TOKEN", "").strip()
    if (not appid or not token) and SECRET.exists():
        lines = [x.strip() for x in SECRET.read_text(encoding="utf-8").splitlines() if x.strip()]
        if len(lines) >= 2:
            appid = appid or lines[0].split("=")[-1].strip()
            token = token or lines[1].split("=")[-1].strip()
    cluster = os.environ.get("VOLC_CLUSTER", "volcano_tts").strip() or "volcano_tts"
    return appid, token, cluster


def synth(text, out, voice, speed=1.0, pitch=1.0, dry=False):
    appid, token, cluster = load_creds()
    if (not appid or not token) and dry:
        appid, token = appid or "<APPID>", token or "<TOKEN>"
    if not appid or not token:
        sys.stderr.write(
            "缺凭证：把 APPID 与 ACCESS_TOKEN 写进 ~/.dsh/secrets/volc.txt（两行）\n"
            "或设 VOLC_APPID / VOLC_TOKEN 环境变量。\n"
        )
        return 3
    body = {
        "app": {"appid": appid, "token": token, "cluster": cluster},
        "user": {"uid": "yan"},
        "audio": {
            "voice_type": voice,
            "encoding": "mp3",
            "speed_ratio": speed,
            "pitch_ratio": pitch,
            "volume_ratio": 1.0,
        },
        "request": {"reqid": str(uuid.uuid4()), "text": text, "operation": "query"},
    }
    if dry:
        body["app"]["token"] = "***"
        print(json.dumps(body, ensure_ascii=False, indent=2))
        print(f"\n[voice] {voice}  [chars] {len(text)}")
        return 0
    req = urllib.request.Request(
        URL,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer;{token}",
            "Content-Type": "application/json",
            "Connection": "keep-alive",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        sys.stderr.write(f"HTTP {e.code}: {e.read()[:400]!r}\n")
        return 2
    except Exception as e:  # noqa: BLE001
        sys.stderr.write(f"请求失败：{e}\n")
        return 2
    try:
        data = json.loads(raw)
    except Exception:  # noqa: BLE001
        sys.stderr.write(f"返回不是 JSON：{raw[:200]!r}\n")
        return 2
    if data.get("code") != 3000:
        sys.stderr.write(f"合成失败 code={data.get('code')} msg={data.get('message')}\n")
        return 1
    audio = base64.b64decode(data["data"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(audio)
    print(f"ok {out} {len(audio)}B voice={voice} chars={len(text)}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="?")
    ap.add_argument("-o", "--out", default=str(ROOT / "tmp" / "tts-volc.mp3"))
    ap.add_argument("--voice", default="zh_female_cancan_mars_bigtts")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--pitch", type=float, default=1.0)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--voices", action="store_true")
    a = ap.parse_args()
    if a.voices:
        for v, desc in VOICES:
            print(f"{v:45s} {desc}")
        return 0
    if not a.text:
        ap.print_help()
        return 2
    return synth(a.text, Path(a.out), a.voice, a.speed, a.pitch, a.dry)


if __name__ == "__main__":
    sys.exit(main())
