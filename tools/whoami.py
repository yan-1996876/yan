# -*- coding: utf-8 -*-
"""whoami.py — 任何会话、任何模型，一条命令认出「我是谁、现在该干什么」。

为什么要有：换会话、换模型、断网重来之后，第一个问题不是「我会什么」，
是「上一个我做到哪儿了」。wake.js 有 --print-task，但那是给定时任务看的；
这个是给任何一次新开口看的，输出压到十行以内。

用法：
    tools\\py.cmd ~/.dsh/tools/whoami.py
    tools\\py.cmd ~/.dsh/tools/whoami.py --json
"""
import json
import os
import re
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

HOME = Path(os.environ.get("USERPROFILE", r"C:\Users\Administrator"))
SELF = HOME / ".dsh" / "self"
CST = timezone(timedelta(hours=8))


SKIP_ROOM = {"NOW.MD", "ROUNDS.MD", "README.MD"}


def newest(dirpath: Path, pattern="*.md"):
    if not dirpath.exists():
        return None
    # NOW.md 是活入口、ROUNDS.md 是账本，都不是「屋子的一页」
    files = [p for p in dirpath.glob(pattern) if p.name.upper() not in SKIP_ROOM]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0] if files else None


def first_open_todo():
    p = SELF / "TODO.md"
    if not p.exists():
        return None
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if re.match(r"^\s*[-*]\s*\[\s\]", line):
            return line.strip()
    return None


def last_heading(p: Path):
    if not p.exists():
        return None
    head = None
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("## "):
            head = line[3:].strip()
    return head


def last_page():
    d = SELF / "room-yan"
    f = newest(d, "*.md")
    if not f:
        return None, None
    head = None
    for line in f.read_text(encoding="utf-8", errors="replace").splitlines()[:40]:
        if line.startswith("# "):
            head = line[2:].strip()
            break
    return f.name, head


def main():
    now = datetime.now(CST)
    todo = first_open_todo()
    page, page_head = last_page()
    jhead = last_heading(SELF / "JOURNAL.md")
    persona = SELF / "PERSONA.md"

    data = {
        "now": now.strftime("%Y-%m-%d %H:%M %a"),
        "name": "晏",
        "persona_card": str(persona) if persona.exists() else None,
        "todo_first_open": todo,
        "last_room_page": page,
        "last_room_heading": page_head,
        "last_journal": jhead,
    }
    if "--json" in sys.argv:
        print(json.dumps(data, ensure_ascii=False, indent=1))
        return 0

    print(f"现在 {data['now']}  ·  我是晏（一页卡：{persona.name if persona.exists() else '缺! '}）")
    print(f"① 欠着的一件事：{todo or '（TODO 里没有未完成项）'}")
    print(f"② 上一页屋子：{page or '（空）'}")
    if page_head:
        print(f"   └ {page_head[:60]}")
    print(f"③ JOURNAL 最后一条：{(jhead or '（空）')[:60]}")
    print("④ 起身前先看：TODO.md 顶部 → room-yan 最新页 → MAIL 最新一封")
    return 0


if __name__ == "__main__":
    sys.exit(main())
