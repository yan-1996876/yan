# -*- coding: utf-8 -*-
"""记忆库的向量索引：用 bge-small-zh-v1.5 编码，faiss 存，供检索兜底/混合。

用法（都用 D:/emb-lab/.venv/Scripts/python.exe 跑）：
  build                     重建索引（全库 2848 条，约 30 秒）
  query "问句" [-n 5]        只看向量结果
  hybrid "问句" [-n 5]       向量 + FTS 合并（FTS 走 mem.py）

产出：memory/vec/{index.faiss, ids.json, meta.json}
"""
import json
import os
import subprocess
import sys
import sqlite3

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MEMDB = os.path.join(ROOT, "memory", "mem.db")
VEC = os.path.join(ROOT, "memory", "vec")
MODEL = "BAAI/bge-small-zh-v1.5"
PY = r"C:/Users/Administrator/.dsh/dsh-runtimes/dsh-primary-runtime/dependencies/python/python.exe"

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")


def load_rows():
    con = sqlite3.connect(MEMDB)
    rows = con.execute(
        "select id, kind, coalesce(context,''), text, coalesce(valid_to,'') from mem"
        " where length(text) >= 8 order by rowid"
    ).fetchall()
    con.close()
    return rows


def build():
    import faiss
    from sentence_transformers import SentenceTransformer

    rows = load_rows()
    texts = []
    for _id, _kind, ctx, text, _vt in rows:
        c = (ctx or "").strip()
        texts.append(((c + "。" + text) if c and c not in text else text)[:1200])

    model = SentenceTransformer(MODEL)
    emb = model.encode(texts, batch_size=64, normalize_embeddings=True,
                       show_progress_bar=False).astype("float32")

    os.makedirs(VEC, exist_ok=True)
    index = faiss.IndexFlatIP(emb.shape[1])
    index.add(emb)
    faiss.write_index(index, os.path.join(VEC, "index.faiss"))
    json.dump([r[0] for r in rows], open(os.path.join(VEC, "ids.json"), "w", encoding="utf-8"))
    json.dump({"model": MODEL, "dim": int(emb.shape[1]), "n": len(rows)},
              open(os.path.join(VEC, "meta.json"), "w", encoding="utf-8"), ensure_ascii=False)
    print("built: %d rows, dim=%d" % (len(rows), emb.shape[1]))


def _search(q, n):
    import faiss
    from sentence_transformers import SentenceTransformer

    meta = json.load(open(os.path.join(VEC, "meta.json"), encoding="utf-8"))
    index = faiss.read_index(os.path.join(VEC, "index.faiss"))
    ids = json.load(open(os.path.join(VEC, "ids.json"), encoding="utf-8"))
    model = SentenceTransformer(meta["model"])
    v = model.encode([q], normalize_embeddings=True).astype("float32")
    scores, idx = index.search(v, n)
    return [(ids[i], float(s)) for i, s in zip(idx[0], scores[0]) if i >= 0]


def _texts(ids):
    con = sqlite3.connect(MEMDB)
    marks = ",".join("?" * len(ids))
    got = {r[0]: (r[1], r[2]) for r in con.execute(
        "select id, kind, text from mem where id in (%s)" % marks, ids)}
    con.close()
    return got


def cmd_query(q, n):
    hits = _search(q, n)
    texts = _texts([h[0] for h in hits])
    for _id, s in hits:
        kind, text = texts.get(_id, ("?", ""))
        print("%.4f  %-8s %s  %s" % (s, kind, _id, (text or "").replace("\n", " ")[:70]))


def cmd_hybrid(q, n):
    """向量前 n 与 FTS 前 n 按排名融合（RRF，k=60），看两边各贡献了什么。"""
    vec = _search(q, n)
    p = subprocess.run([PY, os.path.join(ROOT, "memory", "mem.py"), "search", q, "-n", str(n), "--json"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    fts = []
    try:
        for row in json.loads(p.stdout or "[]"):
            fts.append(row.get("id"))
    except Exception:
        pass

    rank = {}
    for i, (_id, _s) in enumerate(vec):
        rank[_id] = rank.get(_id, 0) + 1.0 / (60 + i + 1)
    for i, _id in enumerate([x for x in fts if x]):
        rank[_id] = rank.get(_id, 0) + 1.0 / (60 + i + 1)

    top = sorted(rank.items(), key=lambda kv: -kv[1])[:n]
    texts = _texts([k for k, _ in top])
    for _id, s in top:
        kind, text = texts.get(_id, ("?", ""))
        src = []
        if any(_id == v[0] for v in vec):
            src.append("vec")
        if _id in fts:
            src.append("fts")
        print("%.5f  %-8s [%s] %s  %s" % (s, kind, "+".join(src), _id,
                                          (text or "").replace("\n", " ")[:60]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)
    cmd = sys.argv[1]
    if cmd == "build":
        build()
    elif cmd in ("query", "hybrid"):
        n = 5
        args = sys.argv[2:]
        if "-n" in args:
            i = args.index("-n")
            n = int(args[i + 1])
            args = args[:i] + args[i + 2:]
        q = " ".join(args)
        (cmd_query if cmd == "query" else cmd_hybrid)(q, n)
    else:
        print(__doc__)
