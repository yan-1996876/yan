#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""morning_say.py — 早间问候：读 UTF-8 文本 -> 合成 mp3 -> 发 QQ 语音。"""
import os
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
D = Path(os.path.expanduser("~")) / ".dsh"
TXT = D / "self" / "morning.txt"
MP3 = D / "self" / "morning.mp3"
LOG = D / "self" / "morning.log"
PS = "powershell.exe"
TTS = D / "voice" / "tts.ps1"
NODE = D / "dsh-runtimes" / "dsh-primary-runtime" / "dependencies" / "node" / "bin" / "node.exe"
SEND = D / "tools" / "send-voice.mjs"


def main():
    text = TXT.read_text(encoding="utf-8").strip()
    for p in (MP3,):
        if p.exists():
            try:
                p.unlink()
            except OSError:
                pass
    subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(TTS),
                    "-Text", text, "-Voice", "yan", "-OutFile", str(MP3)],
                   capture_output=True)
    if not MP3.exists():
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("TTS-FAIL\n")
        print("TTS-FAIL")
        return 1
    subprocess.run([str(NODE), str(SEND), str(MP3)], capture_output=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write("ok\n")
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
