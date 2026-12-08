#!/usr/bin/env python
"""qq-inbox: 把 QQ 机器人那边的对话捞出来看（只读）。

用法:
  qq-inbox.py                # 最近 20 条他说的话
  qq-inbox.py --since 2h     # 只要最近两小时
  qq-inbox.py --all          # 连我回的也看
  qq-inbox.py --list         # 只列识别到的 QQ 会话

为什么需要它: QQ 消息进的是独立会话，这个窗口看不到。
识别办法: 会话里出现过 .dsh-qqbot/media/ 的图片或视频（附件），
          或出现过 QQ 信封 `[群号] 谁 (@you)` 这类文本。
          当前正在跑的会话（DSH_SESSION_ID）默认跳过——那里的消息本来就看得见。
"""
import argparse
import datetime as dt
import json
import os
import re
import sys

import zstandard
from pathlib import Path

SESS = Path(r"C:\Users\Administrator\.dsh\sessions")
MARK = ".dsh-qqbot"
SELF = os.environ.get("DSH_SESSION_ID", "")
# QQ 信封：`[      群号] 昵称 (@you)` 或 `[私聊] 昵称`
QQ_ENV = re.compile(r"\]\s*[^\]\n]{0,40}\(@you\)|bot-me\s*\(@you\)")

INJECT_PREFIX = (
    "<system-reminder>",
    "Current runtime context",
    "Time sampled",
    "<hindsight_knowledge",
    "This is an unattended",
)


def frames(path: Path) -> str:
    blob = path.read_bytes()
    dctx = zstandard.ZstdDecompressor()
    out, i = [], 0
    while i < len(blob):
        obj = dctx.decompressobj()
        chunk = obj.decompress(blob[i:])
        if not chunk:
            break
        out.append(chunk)
        rest = obj.unused_data
        used = len(blob) - i - len(rest)
        if used <= 0:
            break
        i += used
    return b"".join(out).decode("utf-8", "replace")


def text_of(msg):
    if isinstance(msg, str):
        return msg
    parts = []
    for c in msg.get("content") or []:
        if isinstance(c, dict) and c.get("type") == "text":
            parts.append(c.get("text") or "")
    return "\n".join(parts)


def collect(f: Path):
    """返回 (is_qq, [(when, role, text)], title)"""
    events = []
    is_qq = False
    title = ""
    for line in frames(f).split("\n"):
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        t = ev.get("type")
        if t == "session/title":
            title = str((ev.get("data") or {}).get("title") or title)
        if t not in ("user/message", "assistant/message"):
            continue
        data = ev.get("data") or {}
        msg = data.get("message") if t == "assistant/message" else data
        msg = msg or {}
        body = text_of(msg)
        if MARK in body or QQ_ENV.search(body):
            is_qq = True
        src = (msg.get("source") or {}).get("kind")
        if t == "user/message" and src not in (None, "user"):
            continue
        if not body.strip():
            continue
        head = body.lstrip()
        if head.startswith(INJECT_PREFIX):
            continue
        ts = ev.get("time")
        when = dt.datetime.fromtimestamp(ts / 1000).astimezone() if isinstance(ts, (int, float)) else None
        events.append((when, "他" if t == "user/message" else "我", body.strip()))
    return is_qq, events, title


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--include-self", action="store_true", help="也扫当前会话（会看到重复）")
    a = ap.parse_args()

    cutoff = None
    if a.since:
        unit = a.since[-1].lower()
        n = float(a.since[:-1])
        delta = {"m": 60, "h": 3600, "d": 86400}.get(unit)
        if not delta:
            sys.exit("--since 只认 m/h/d，例如 2h")
        cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=n * delta)

    rows, qq_sessions = [], []
    for f in SESS.rglob("session.v4.jsonl.zstd"):
        if not a.include_self and SELF and SELF in str(f):
            continue
        try:
            is_qq, events, title = collect(f)
        except Exception as e:
            print(f"[skip] {f.parent.name}: {e}", file=sys.stderr)
            continue
        if not is_qq:
            continue
        last = max((e[0] for e in events if e[0]), default=None)
        qq_sessions.append((last, f, title, len(events)))
        for when, role, body in events:
            if role == "我" and not a.all:
                continue
            if cutoff and when and when < cutoff:
                continue
            rows.append((when, f.parent.name[:18], role, body))

    if a.list:
        for last, f, title, n in sorted(qq_sessions, key=lambda x: (x[0] is None, x[0] or 0), reverse=True):
            stamp = last.strftime("%m-%d %H:%M") if last else "--"
            print(f"{stamp}  {n:4d}条  {title[:20]:20s}  {f.parent.name}")
        return

    if not rows:
        print("（没有新消息）")
        return
    rows.sort(key=lambda x: (x[0] is None, x[0]))
    for when, sess, role, body in rows[-a.limit:]:
        stamp = when.strftime("%m-%d %H:%M:%S") if when else "  --  "
        print(f"[{stamp}] {role}: {body[:500]}")


if __name__ == "__main__":
    main()
