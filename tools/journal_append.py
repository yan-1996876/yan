# -*- coding: utf-8 -*-
"""journal_append.py — 往 JOURNAL.md 追加一条，时间戳由机器取，不由人估。

为什么要这个工具：2026-12-06 一天内我手写了两次未来时间（13:02/13:16/13:38 与实际 12:41
不符，13:04 与实际 12:38 不符）。根子不是不认真，是「我觉得过了这么久」本身就是错的。
把时间戳交给 `datetime.now()`，这类错从根上没了。

用法：
    py.cmd tools/journal_append.py --title "标题" --body-file tmp/body.md
    py.cmd tools/journal_append.py --title "标题" --body "正文"
    py.cmd tools/journal_append.py --title "标题" --body-file ... --dry
"""
import argparse
import datetime
import shutil
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

J = Path(r"C:/Users/Administrator/.dsh/self/JOURNAL.md")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", required=True)
    ap.add_argument("--body", default="")
    ap.add_argument("--body-file", default="")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    if a.body_file:
        body = Path(a.body_file).read_text(encoding="utf-8").strip()
    else:
        body = a.body.strip()
    if not body:
        print("正文为空，不写。")
        return 2

    now = datetime.datetime.now()
    head = f"## {now.strftime('%Y-%m-%d %H:%M')} — {a.title}"
    entry = f"\n{head}\n\n{body}\n"

    if a.dry:
        print(entry)
        return 0

    if head in J.read_text(encoding="utf-8"):
        print("已存在同标题同分钟条目，跳过。")
        return 0

    shutil.copy2(J, J.with_name(f"JOURNAL.md.bak-{now.strftime('%Y%m%d-%H%M%S')}"))
    s = J.read_text(encoding="utf-8")
    J.write_text(s.rstrip("\n") + "\n" + entry, encoding="utf-8")
    print(f"已追加：{head}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
