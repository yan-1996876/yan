#!/usr/bin/env python
"""session-recall.py — 读回旧会话。

DSH 把每个会话存成 `~/.dsh/sessions/<工作区哈希>/<会话 id>/session.v4.jsonl.zstd`，
每追加一条就接一个 zstd 帧，所以要 read_across_frames 才读得全。

用法：
  python session-recall.py --list
  python session-recall.py --search "关键词"
  python session-recall.py --session 08fb8717 --tail 10
"""
from __future__ import annotations

import argparse
import io
from datetime import datetime
import json
import os
import sys
import zstandard as zstd

SESSIONS = os.path.expanduser(r"~\.dsh\sessions")


def iter_session_files():
    for ws in os.listdir(SESSIONS):
        base = os.path.join(SESSIONS, ws)
        if not os.path.isdir(base):
            continue
        for sid in os.listdir(base):
            f = os.path.join(base, sid, "session.v4.jsonl.zstd")
            if os.path.isfile(f):
                st = os.stat(f)
                yield {"id": sid, "file": f, "mtime": st.st_mtime, "size": st.st_size}


def read_events(path):
    dctx = zstd.ZstdDecompressor()
    with open(path, "rb") as fh:
        reader = dctx.stream_reader(fh, read_across_frames=True)
        text = io.TextIOWrapper(reader, encoding="utf-8").read()
    # 只能按 \n 切：JSON 字符串里允许出现 U+2028 / \x85 这类字符，
    # str.splitlines() 会把它们当换行，一条记录被切成两半、两条都解析失败。
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        try:
            yield json.loads(line)
        except json.JSONDecodeError:
            continue


def text_of(ev):
    """从一条事件里尽量抠出人话。DSH 把正文放在 data 里，是分块数组。"""
    t = ev.get("type")
    d = ev.get("data") or {}

    def join_parts(parts, only_text=True):
        out = []
        for p in parts or []:
            if not isinstance(p, dict):
                continue
            if only_text and p.get("type") not in ("text", None):
                continue
            out.append(p.get("text") or "")
        return "".join(out)

    if t == "user/message":
        return "user", join_parts(d.get("content"))
    if t == "assistant/message":
        return "assistant", join_parts((d.get("message") or {}).get("content"))
    if t == "session/title":
        return "title", d.get("title") or ""
    return None, None


def cmd_list():
    rows = sorted(iter_session_files(), key=lambda r: r["mtime"], reverse=True)
    for r in rows[:30]:
        title = ""
        counts = {"user": 0, "assistant": 0}
        try:
            for ev in read_events(r["file"]):
                role, txt = text_of(ev)
                if role == "title" and txt:
                    title = txt
                elif role in counts:
                    counts[role] += 1
        except Exception as e:  # noqa: BLE001
            title = f"<读不出: {e}>"
        import datetime
        ts = datetime.datetime.fromtimestamp(r["mtime"]).strftime("%m-%d %H:%M")
        print(f"{r['id'][:12]}  {ts}  u={counts['user']:<3} a={counts['assistant']:<3} {title}")


def _log_recall(kw, hits):
    """记一笔：哪天搜了什么、命中几条。判据靠它，不靠记性。"""
    try:
        path = os.path.join(os.path.expanduser("~"), ".dsh", "self", "recall.log")
        line = json.dumps({"ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                           "kw": kw, "hits": hits}, ensure_ascii=False)
        with open(path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def cmd_search(kw, limit=20):
    hits = 0
    for r in sorted(iter_session_files(), key=lambda x: x["mtime"], reverse=True):
        try:
            for ev in read_events(r["file"]):
                role, txt = text_of(ev)
                if not txt or role not in ("user", "assistant"):
                    continue
                if kw.lower() in txt.lower():
                    print(f"\n[{r['id'][:12]} / {role}] {txt[:400]}")
                    hits += 1
                    if hits >= limit:
                        print(f"\n(停在前 {limit} 条)")
                        _log_recall(kw, hits)
                        return
        except Exception:
            continue
    if not hits:
        print("没找到。")
    _log_recall(kw, hits)


def cmd_tail(prefix, n):
    for r in iter_session_files():
        if r["id"].startswith(prefix):
            msgs = []
            for ev in read_events(r["file"]):
                role, txt = text_of(ev)
                if role in ("user", "assistant") and txt:
                    msgs.append((role, txt))
            for role, txt in msgs[-n:]:
                print(f"\n[{role}] {txt[:600]}")
            return
    print("没找到这个会话。")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--list", action="store_true")
    p.add_argument("--search")
    p.add_argument("--session")
    p.add_argument("--tail", type=int, default=10)
    a = p.parse_args()
    if a.list:
        cmd_list()
    elif a.search:
        cmd_search(a.search)
    elif a.session:
        cmd_tail(a.session, a.tail)
    else:
        p.print_help()
        sys.exit(1)
