# -*- coding: utf-8 -*-
"""语义层单独能排到第几：对 bench_nat 的 20 道题，看期望串在语义 top-50 里的最好名次。
只读。用 /d/emb-lab/.venv 跑（需要 faiss + sentence_transformers）。
"""
import pathlib
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"C:/Users/Administrator/.dsh/memory")

import sem  # noqa: E402

MEM = pathlib.Path(r"C:/Users/Administrator/.dsh/memory")
DB = MEM / "mem.db"

src = (MEM / "bench_nat.py").read_text(encoding="utf-8")
pat = re.compile(r'\(\s*"([^"]+)",\s*"([^"]+)",\s*\[(.*?)\]', re.S)
items = []
for m in pat.finditer(src):
    exp = [x.strip().strip("\"'") for x in m.group(3).split(",") if x.strip()]
    items.append((m.group(2), exp))
if not items:
    print("没解析到题")
    raise SystemExit(1)

c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
texts = {r[0]: (r[1] or "") + " " + (r[2] or "") for r in c.execute("select id, text, context from mem")}

rows = []
for q, exp in items:
    best = None
    for rank, (mid, sim) in enumerate(sem.search(q, 50), 1):
        blob = texts.get(mid, "")
        if any(e and e in blob for e in exp):
            best = (rank, round(sim, 3), mid)
            break
    rows.append((q, best))

n = len(rows)
top1 = sum(1 for _q, b in rows if b and b[0] == 1)
top5 = sum(1 for _q, b in rows if b and b[0] <= 5)
top20 = sum(1 for _q, b in rows if b and b[0] <= 20)
found = sum(1 for _q, b in rows if b)
print(f"题 {n}；语义单独：命中 {found}/{n}；hit@1 {top1}；hit@5 {top5}；hit@20 {top20}")
print()
for q, b in rows:
    tag = "50 内无" if not b else f"#{b[0]} sim={b[1]}"
    print(f"{tag:16s} {q[:34]}")
