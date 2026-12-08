#!/usr/bin/env python
"""handoff.py — 给「自动交接」用：读出别的会话最近说了什么。

只读，不改任何东西。输出一段 markdown，空的时候输出空字符串。
规则：
  - 扫 ~/.dsh/sessions/*/session-*/session.v4.jsonl.zstd
  - 按 mtime 倒序
  - 跳过 90 秒内还在写的文件（那是当前会话）
  - 最多取 3 个会话，每个取最后 2 轮
  - 总长压到 900 字以内
"""
from __future__ import annotations

import io
import json
import os
import sys
import time

try:
    import zstandard as zstd
except Exception:
    print("")
    sys.exit(0)

SESSIONS = os.path.expanduser(r"~\.dsh\sessions")
SKIP_RECENT_SEC = 90
MAX_SESSIONS = 3
MAX_TURNS = 2
MAX_CHARS = 900


SELF_ID = (os.environ.get("DSH_SESSION_ID") or "").strip()


def iter_files():
    try:
        ws_list = os.listdir(SESSIONS)
    except OSError:
        return
    for ws in ws_list:
        base = os.path.join(SESSIONS, ws)
        if not os.path.isdir(base):
            continue
        try:
            sids = os.listdir(base)
        except OSError:
            continue
        for sid in sids:
            if SELF_ID and sid == SELF_ID:
                continue
            f = os.path.join(base, sid, "session.v4.jsonl.zstd")
            if os.path.isfile(f):
                yield f, os.stat(f).st_mtime


def read_events(path):
    dctx = zstd.ZstdDecompressor()
    try:
        with open(path, "rb") as fh:
            reader = dctx.stream_reader(fh, read_across_frames=True)
            text = io.TextIOWrapper(reader, encoding="utf-8").read()
    except Exception:
        return
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        yield ev


def text_of(ev):
    t = ev.get("type")
    d = ev.get("data") or {}

    def join(parts):
        out = []
        for p in parts or []:
            if not isinstance(p, dict):
                continue
            if p.get("type") not in ("text", None):
                continue
            out.append(p.get("text") or "")
        return "".join(out).strip()

    if t == "session/title":
        return "title", (d.get("title") or "").strip()
    if t == "user/message":
        return "user", join(d.get("content"))
    if t == "assistant/message":
        return "assistant", join((d.get("message") or {}).get("content"))
    return None, None


def main():
    now = time.time()
    rows = []
    for f, mtime in iter_files():
        if now - mtime < SKIP_RECENT_SEC:
            continue
        rows.append((mtime, f))
    rows.sort(reverse=True)

    blocks = []
    used = 0
    for mtime, f in rows[: MAX_SESSIONS * 2]:
        if len(blocks) >= MAX_SESSIONS:
            break
        title = ""
        turns = []
        for ev in read_events(f):
            kind, txt = text_of(ev)
            if kind == "title" and txt:
                title = txt
            elif kind in ("user", "assistant") and txt:
                flat = " ".join(txt.split())
                if kind == "user" and (
                    flat.startswith("Time sampled")
                    or flat.startswith("Current runtime context")
                    or flat.startswith("<")
                    or "Reminder — this repo" in flat
                ):
                    continue
                turns.append((kind, flat))
        if not turns:
            continue
        tail = turns[-MAX_TURNS * 2:]
        lines = []
        for kind, txt in tail:
            if len(txt) > 120:
                txt = txt[:120].rstrip() + "…"
            who = "他" if kind == "user" else "我"
            lines.append(f"- {who}：{txt}")
        when = time.strftime("%m-%d %H:%M", time.localtime(mtime))
        head = f"**{title or '(无标题会话)'}** · {when}"
        block = head + "\n" + "\n".join(lines)
        if used + len(block) > MAX_CHARS:
            break
        blocks.append(block)
        used += len(block)

    print("\n\n".join(blocks).strip())


if __name__ == "__main__":
    main()
