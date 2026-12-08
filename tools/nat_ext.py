# -*- coding: utf-8 -*-
"""整句 20 题上比较 fts / 向量补位（ext）/ 等权融合（hybrid）。

判据与 bench_nat.py 一致：期望串任一出现在前 5 条正文里算命中。
"""
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "memory"))
sys.stdout.reconfigure(encoding="utf-8")

import bench_nat  # noqa: E402
import mem_vec  # noqa: E402

DB = Path(os.environ.get("MEM_DB") or r"C:\Users\Administrator\.dsh\memory\mem.db")
N_POOL = 8
N_OUT = 5
K = 60


def fts_ids(q):
    r = subprocess.run([bench_nat.PY, str(bench_nat.MEM), "search", q, "-n", str(N_POOL), "--budget", "600", "--json"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        rows = json.loads(r.stdout or "[]")
    except Exception:
        return []
    return [row.get("id") for row in rows if row.get("id")]


def texts(ids):
    if not ids:
        return []
    con = sqlite3.connect(str(DB))
    q = "select id, text from mem where id in (%s)" % ",".join("?" * len(ids))
    got = {i: t for i, t in con.execute(q, ids)}
    con.close()
    return [got.get(i) or "" for i in ids]


def rrf(ids_a, ids_b, wa=1.0, wb=1.0):
    s = {}
    for w, ids in ((wa, ids_a), (wb, ids_b)):
        for r, i in enumerate(ids):
            s[i] = s.get(i, 0.0) + w / (K + r + 1)
    return [i for i, _ in sorted(s.items(), key=lambda kv: -kv[1])]


def run(mode):
    h1 = h5 = 0
    miss = []
    for label, q, exp in bench_nat.NAT:
        f = fts_ids(q)
        v = [i for i, _s in mem_vec._search(q, N_POOL)]
        if mode == "fts":
            ids = f[:N_OUT]
        elif mode == "smart":
            if len(q) >= 10:
                ids = rrf(f, v)[:N_OUT]
            else:
                ids = (f[:3] + [i for i in v if i not in f])[:N_OUT]
        elif mode == "ext":
            ids = (f[:3] + [i for i in v if i not in f])[:N_OUT]
        else:
            ids = rrf(f, v)[:N_OUT]
        ts = texts(ids)
        ok1 = any(e.lower() in (ts[0] if ts else "").lower() for e in exp)
        ok5 = any(any(e.lower() in t.lower() for t in ts) for e in exp)
        h1 += ok1
        h5 += ok5
        if not ok5:
            miss.append(label)
    print("%-6s hit@1=%d/20  hit@5=%d/20  miss@5=%s" % (mode, h1, h5, "、".join(miss) or "-"))


if __name__ == "__main__":
    for m in (sys.argv[1:] or ["fts", "ext", "hybrid"]):
        run(m)
