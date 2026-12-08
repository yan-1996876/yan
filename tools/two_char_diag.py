# -*- coding: utf-8 -*-
"""明晚的诊断（她 23:50 的信）：11 道 miss 逐题摊开——抽词 / 答案 id / 在不在池里 / 第几位。

只读，不改任何代码。产出 memory/notes/two-char-diag.md。
"""
import json
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

HERE = Path(r"C:/Users/Administrator/.dsh/memory")
sys.path.insert(0, str(HERE))
os.chdir(HERE)
sys.stdout.reconfigure(encoding="utf-8")

import bench_nat  # noqa: E402
import mem        # noqa: E402

DB = mem.DB
PY = sys.executable
N = 50           # 候选深度：够深才看得见「在池里但排后面」

con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row


def answer_ids(expects):
    ids = []
    for e in expects:
        like = "%" + e + "%"
        for r in con.execute(
            "select id from mem where text like ? or coalesce(context,'') like ?", (like, like)
        ):
            if r["id"] not in ids:
                ids.append(r["id"])
    return ids


def search_ids(q):
    p = subprocess.run([PY, str(HERE / "mem.py"), "search", q, "-n", str(N), "--json"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        rows = json.loads(p.stdout)
    except Exception:
        return [], p.stderr.strip()[:80]
    return [r["id"] for r in rows], ""


def hit1(rows, expects):
    if not rows:
        return False
    blob = (rows[0].get("text") or "") + (rows[0].get("context") or "")
    return any(e.lower() in blob.lower() for e in expects)


rows_out = []
for label, q, expects in bench_nat.NAT:
    ids, err = search_ids(q)
    p = subprocess.run([PY, str(HERE / "mem.py"), "search", q, "-n", "1", "--json"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        first = json.loads(p.stdout)
    except Exception:
        first = []
    if hit1(first, expects):
        continue                      # 只摊开 miss 的
    terms = mem.fallback_terms(q)
    aids = answer_ids(expects)
    pos = "-"
    for a in aids:
        if a in ids:
            pos = str(ids.index(a) + 1)
            break
    else:
        pos = "不在池"
    rows_out.append((label, q, expects, terms, aids, pos, err))

# ---- 输出 ----
lines = ["# 两字词诊断（她 2026-11-11 23:50 的信）", "",
         "候选深度 n=50，纯只读。`抽词` 是 `fallback_terms()` 的原样输出；`答案id` 是期望串命中的库记录；",
         "`位置` 是答案在那 50 条候选里第一次出现的位置（1 起），`不在池` 表示 50 条内没有。", "",
         "| 题 | 抽词 | 答案 id | 位置 |", "|---|---|---|---|"]
for label, q, expects, terms, aids, pos, err in rows_out:
    t = " ".join(terms) if terms else "（空）"
    a = ", ".join(aids[:3]) + (" …" if len(aids) > 3 else "") if aids else "（库里没找到期望串）"
    lines.append(f"| {label} | {t} | {a} | {pos} |")

# 共同点分类
two_char = 0
for label, q, expects, terms, aids, pos, err in rows_out:
    if not terms:
        continue
    short = [t for t in terms if len(t) == 2]
    # 答案记录里有没有那两个字的词、而抽词没抽到
    for a in aids[:3]:
        r = con.execute("select text, coalesce(context,'') ctx from mem where id=?", (a,)).fetchone()
        if not r:
            continue
        body = (r["text"] or "") + (r["ctx"] or "")
        for t in short:
            if t in body and t not in terms:
                two_char += 1
                break

lines += ["", f"## 统计", "",
          f"- miss 题数：**{len(rows_out)}**",
          f"- 命中「答案里有 2 字词、抽词没抽到」的题：**{two_char}**",
          "", "## 回执三行", "",
          f"1. 表在 `memory/notes/two-char-diag.md`",
          f"2. 共同点：{two_char} 道属于「2 字词漏抽」；其余分散",
          "3. 下一步：按约定只有 ≥6 道同因才动一处代码"]

out = HERE / "notes" / "two-char-diag.md"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
print("\nwritten:", out)
