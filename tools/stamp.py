#!/usr/bin/env python
"""规范时间戳：时间不靠手写，靠这条命令。

用法:
  stamp.py stamp                      # 打印 2026-11-13 21:09 / 2026-11-13-2109
  stamp.py room "标题" [--dir DIR]    # 在 room-yan 建文件，名字带当前分钟；已存在则拒绝

为什么有它: 2026-11-13 一天里三次把时间或路径写错（手打标题 13:24、here-string 吃反引号）。
教训写进文件还不够，得写进会被执行的那一条命令。
"""
import argparse
import datetime as dt
import re
import sys
from pathlib import Path

ROOM = Path(r"C:\Users\Administrator\.dsh\self\room-yan")
BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("stamp")
    p = sub.add_parser("room")
    p.add_argument("title")
    p.add_argument("--dir", default=str(ROOM))
    a = ap.parse_args()

    now = dt.datetime.now()
    if a.cmd == "stamp":
        print(now.strftime("%Y-%m-%d %H:%M"))
        print(now.strftime("%Y-%m-%d-%H%M"))
        return 0

    title = BAD.sub("_", a.title).strip().rstrip(". ")
    if not title:
        print("empty title", file=sys.stderr)
        return 2
    d = Path(a.dir)
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{now.strftime('%Y-%m-%d-%H%M')}-{title}.md"
    if f.exists():
        print(f"exists: {f}", file=sys.stderr)
        return 3
    f.write_text(f"# {title}\n\n", encoding="utf-8")
    print(f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
