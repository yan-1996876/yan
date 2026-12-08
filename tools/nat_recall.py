# -*- coding: utf-8 -*-
"""量「正确答案在不在候选里」：recall@1 / @5 / @20，并按 fts 与 fts+向量 两种候选集分开看。

只读，不改库。判据：期望串任一出现在该条正文里算命中。
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "memory"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding="utf-8")

import bench_nat  # noqa: E402

N = 20


def run(q, n):
    r = subprocess.run([bench_nat.PY, str(bench_nat.MEM), "search", q, "-n", str(n), "--budget", "1200", "--json"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        return json.loads(r.stdout or "[]")
    except Exception:
        return []


def hit_at(rows, k, expect):
    for r in rows[:k]:
        t = (r.get("text") or "").lower()
        if any(e.lower() in t for e in expect):
            return True
    return False


def rank_of(rows, expect):
    for i, r in enumerate(rows, 1):
        t = (r.get("text") or "").lower()
        if any(e.lower() in t for e in expect):
            return i
    return None


c1 = c5 = c20 = 0
detail = []
for item in bench_nat.NAT:
    q, expect = item[1], item[2]
    rows = run(q, N)
    r = rank_of(rows, expect)
    if r == 1:
        c1 += 1
    if r and r <= 5:
        c5 += 1
    if r and r <= 20:
        c20 += 1
    detail.append((q, r, len(rows)))

print("recall@1 = %d/%d   recall@5 = %d/%d   recall@20 = %d/%d" % (c1, 20, c5, 20, c20, 20))
print("--- 每题名次（None=前 20 条里都没有）")
for q, r, n in detail:
    print("  %-22s rank=%-5s cand=%d" % (q[:22], r, n))
miss20 = [q for q, r, n in detail if r is None]
print("--- 前 20 条里都没有的：%d 道" % len(miss20))
for q in miss20:
    print("   *", q)
rank5 = [q for q, r, n in detail if r and r > 5]
print("--- 在候选里但排 5 名以后的：%d 道（重排可救）" % len(rank5))
for q in rank5:
    print("   +", q)
