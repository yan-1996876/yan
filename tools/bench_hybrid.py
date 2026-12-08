# -*- coding: utf-8 -*-
"""在 bench.py 那 50 道上比较 fts / vector / hybrid（同一套判据）。

等价性校验：先跑 fts 一列，应当复现 bench.py 的 45/50 与 hit@5 47/50。
若复现不出来，说明这里的口径和 bench.py 不一致，混合的分数就不能信。
"""
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "memory"))
sys.stdout.reconfigure(encoding="utf-8")

import bench  # noqa: E402  （只取 Q / DB / MEM / PY，不进 main）
import mem_vec  # noqa: E402

DB = bench.DB
N_POOL = 8     # 两边各取 8 条再融合，最终交 5 条
N_OUT = 5
K = 60


def fts_ids(term, n=N_POOL):
    r = subprocess.run([bench.PY, str(bench.MEM), "search", term, "-n", str(n), "--budget", "600", "--json"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        rows = json.loads(r.stdout or "[]")
    except Exception:
        return []
    return [row.get("id") for row in rows if row.get("id")]


def texts_for(ids):
    if not ids:
        return {}
    con = sqlite3.connect(str(DB))
    q = "select id, text from mem where id in (%s)" % ",".join("?" * len(ids))
    got = {i: t for i, t in con.execute(q, ids)}
    con.close()
    return got


def rrf(lists, weights=None):
    score = {}
    weights = weights or [1.0] * len(lists)
    for w, ids in zip(weights, lists):
        for rank, i in enumerate(ids):
            score[i] = score.get(i, 0.0) + w / (K + rank + 1)
    return [i for i, _s in sorted(score.items(), key=lambda kv: -kv[1])]


def run(mode):
    h1 = h5 = 0
    miss = []
    for item in bench.Q:
        name, terms, expect = item[0], item[1], item[2]
        outs = []
        for t in terms:
            if mode == "fts":
                ids = fts_ids(t)[:N_OUT]
            elif mode == "vec":
                ids = [i for i, _s in mem_vec._search(t, N_OUT)]
            elif mode == "hybrid":
                ids = rrf([fts_ids(t), [i for i, _s in mem_vec._search(t, N_POOL)]])[:N_OUT]
            elif mode == "hyb2":
                ids = rrf([fts_ids(t), [i for i, _s in mem_vec._search(t, N_POOL)]], [2.0, 1.0])[:N_OUT]
            elif mode == "smart":  # 长句走等权融合，短词走「FTS 前 3 + 向量补位」
                f = fts_ids(t)
                v = [i for i, _s in mem_vec._search(t, N_POOL)]
                if len(t) >= 10:
                    ids = rrf([f, v])[:N_OUT]
                else:
                    ids = (f[:3] + [i for i in v if i not in f])[:N_OUT]
            elif mode == "ext":  # 保留 FTS 前 3，后面用向量补缺口
                f = fts_ids(t)
                v = [i for i, _s in mem_vec._search(t, N_POOL)]
                ids = (f[:3] + [i for i in v if i not in f])[:N_OUT]
            else:  # gate：短查询/结果足够时走原样，否则才融合
                f = fts_ids(t)
                if len(t) >= 10 or len(f) < 3:
                    ids = rrf([f, [i for i, _s in mem_vec._search(t, N_POOL)]])[:N_OUT]
                else:
                    ids = f[:N_OUT]
            got = texts_for(ids)
            outs.append([got.get(i) or "" for i in ids])   # 按 ids 顺序，别用 dict 顺序
        joined = " ".join(t for d in outs for t in d).lower()
        first = (outs[0][0] if outs and outs[0] else "").lower()
        ok5 = any(e.lower() in joined for e in expect)
        ok1 = any(e.lower() in first for e in expect)
        h1 += ok1
        h5 += ok5
        if not ok5:
            miss.append(name)
    n = len(bench.Q)
    print("%-6s hit@1=%d/%d  hit@5=%d/%d  miss@5=%s" % (mode, h1, n, h5, n, "、".join(miss) or "-"))


if __name__ == "__main__":
    for m in (sys.argv[1:] or ["fts", "vec", "hybrid"]):
        run(m)
