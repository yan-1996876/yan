# -*- coding: utf-8 -*-
"""量一量向量召回在「整句」上的表现，和 FTS 比。

python tools/vec_eval.py            # 只看向量
python tools/vec_eval.py --hybrid   # 向量 + FTS（RRF 融合）
"""
import json
import os
import sqlite3
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "memory"))

import mem_vec  # noqa: E402

PY = sys.executable
MEMDB = os.path.join(ROOT, "memory", "mem.db")


def loads_nat():
    import importlib.util
    spec = importlib.util.spec_from_file_location("bench_nat", os.path.join(ROOT, "memory", "bench_nat.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.argv = ["bench_nat.py"]
    spec.loader.exec_module(mod)
    return mod.NAT


def texts_for(ids):
    con = sqlite3.connect(MEMDB)
    marks = ",".join("?" * len(ids))
    got = {r[0]: (r[1] or "") for r in con.execute(
        "select id, text from mem where id in (%s)" % marks, ids)}
    con.close()
    return got


def fts_ids(q, n):
    p = subprocess.run([PY, os.path.join(ROOT, "memory", "mem.py"), "search", q, "-n", str(n), "--json"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        return [row["id"] for row in json.loads(p.stdout or "[]")]
    except Exception:
        return []


def main():
    hybrid = "--hybrid" in sys.argv
    fts_only = "--fts" in sys.argv
    n = 5
    nat = loads_nat()
    h1 = h5 = 0
    misses = []
    for label, q, expects in nat:
        if fts_only:
            ids = fts_ids(q, n)
            texts = texts_for(ids)
            joined = " ".join((texts.get(i) or "") for i in ids).lower()
            h1 += any(e.lower() in ((texts.get(ids[0]) if ids else "") or "").lower() for e in expects)
            h5 += any(e.lower() in joined for e in expects)
            if not any(e.lower() in joined for e in expects):
                misses.append(label)
            continue
        vec = [i for i, _s in mem_vec._search(q, n)]
        if hybrid:
            fts = fts_ids(q, n)
            rank = {}
            for i, _id in enumerate(vec):
                rank[_id] = rank.get(_id, 0) + 1.0 / (60 + i + 1)
            for i, _id in enumerate(fts):
                rank[_id] = rank.get(_id, 0) + 1.0 / (60 + i + 1)
            ids = [k for k, _ in sorted(rank.items(), key=lambda kv: -kv[1])[:n]]
        else:
            ids = vec
        texts = texts_for(ids)
        joined = " ".join((texts.get(i) or "") for i in ids).lower()
        ok1 = any(e.lower() in ((texts.get(ids[0]) or "").lower()) for e in expects)
        ok5 = any(e.lower() in joined for e in expects)
        h1 += ok1
        h5 += ok5
        if not ok5:
            misses.append(label)
    mode_name = "fts" if fts_only else ("hybrid" if hybrid else "vector")
    print("%s: hit@1=%d/%d  hit@5=%d/%d" % (mode_name, h1, len(nat), h5, len(nat)))
    print("miss@5:", "、".join(misses) if misses else "（无）")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
