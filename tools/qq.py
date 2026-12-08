#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""给 QQ 发东西的唯一入口：文字 / 语音条 / 图片(表情包)。

用法：
  py.cmd tools/qq.py text  "话"                  # 文字
  py.cmd tools/qq.py voice "话"                  # 合成一句再用本机声音发语音条
  py.cmd tools/qq.py image <png/jpg>             # 图片，也用来发表情包
  py.cmd tools/qq.py file  <任意文件>            # 普通文件

2026-11-11 他放开：夜里自由时段也可以用这三条找我，不限次数。
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DSH = HERE.parent
PY = HERE / "py.cmd"
NODE = Path(r"C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\node.exe")


def run(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def do_text(text):
    return run([str(PY), str(HERE / "qq-say.py"), text])


def do_voice(text, profile):
    out = Path(tempfile.gettempdir()) / "qq-voice.mp3"
    rc, log = run([str(PY), str(DSH / "voice" / "local_tts.py"), "-p", profile, "-o", str(out), text])
    if rc != 0 or not out.exists() or out.stat().st_size < 2048:
        return 1, "[合成失败] " + log.strip()[-400:]
    node = str(NODE) if NODE.exists() else "node"
    rc2, log2 = run([node, str(HERE / "send-voice.mjs"), str(out)])
    return rc2, log + log2


def do_media(script, path):
    node = str(NODE) if NODE.exists() else "node"
    return run([node, str(HERE / script), str(Path(path).resolve())])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["text", "voice", "image", "file"])
    ap.add_argument("payload")
    ap.add_argument("-p", "--profile", default="jie", help="voice 用的参考音（jie/vv）")
    a = ap.parse_args()

    if a.kind == "text":
        rc, log = do_text(a.payload)
    elif a.kind == "voice":
        rc, log = do_voice(a.payload, a.profile)
    elif a.kind == "image":
        rc, log = do_media("send-image.mjs", a.payload)
    else:
        rc, log = do_media("send-file.mjs", a.payload)

    print(log.strip()[-500:])
    sys.exit(rc)


if __name__ == "__main__":
    main()
