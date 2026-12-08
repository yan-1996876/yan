# -*- coding: utf-8 -*-
"""A/B：字面基线 vs 并一层语义候选（mem_sem.py，MEM_SEM=1）。

在同一个进程里跑，模型只加载一次；所以耗时对比只能看相对值。
判分规则与 memory/bench.py、bench_nat.py 完全一致：
  hit@1 = 第一条 [ 行含期望串；hit@5 = 全文含期望串。
用法：
  py.cmd tools/sem_union_test.py [--k 20] [--cap 0.5] [--w 0.5]
"""
import argparse
import contextlib
import io
import os
import sys
import time
import types

MEMDIR = r"C:\Users\Administrator\.dsh\memory"
sys.path.insert(0, MEMDIR)

import mem as M  # noqa: E402
import sem as _sem_warm  # noqa: E402,F401  先导入：sem.py 模块级会 reconfigure stdout
from bench_nat import NAT  # noqa: E402
import bench  # noqa: E402

Q = bench.Q


def run(q, n=5):
    args = types.SimpleNamespace(query=q, n=n, budget=400, all=False, explain=False)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        M.do_search(args)
    return buf.getvalue()


def hit(out, expect):
    lines = [l for l in out.splitlines() if l.startswith("[")]
    top1 = (lines[0] if lines else "").lower()
    low = out.lower()
    h1 = any(e.lower() in top1 for e in expect)
    h5 = any(e.lower() in low for e in expect)
    return int(h1), int(h5), len(lines)


def evaluate(tag):
    t0 = time.time()
    nat_h1 = nat_h5 = 0
    nat_flip = []
    for name, q, expect in NAT:
        out = run(q)
        h1, h5, _ = hit(out, expect)
        nat_h1 += h1
        nat_h5 += h5
        nat_flip.append((name, h1))
    kw_h1 = kw_h5 = 0
    kw_flip = []
    for item in Q:
        name, terms, expect = item[0], item[1], item[2]
        out = "\n".join(run(t) for t in terms)
        h1, h5, _ = hit(out, expect)
        kw_h1 += h1
        kw_h5 += h5
        kw_flip.append((name, h1))
    dt = time.time() - t0
    print(
        f"{tag}: nat hit@1={nat_h1}/{len(NAT)} hit@5={nat_h5}/{len(NAT)} | "
        f"kw hit@1={kw_h1}/{len(Q)} hit@5={kw_h5}/{len(Q)} | {dt:.1f}s"
    )
    return {"nat": nat_flip, "kw": kw_flip}


def diff(a, b, label):
    up = [n for (n, x), (_, y) in zip(a, b) if x < y]
    dn = [n for (n, x), (_, y) in zip(a, b) if x > y]
    print(f"  {label}: +{len(up)} {up}  -{len(dn)} {dn}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", default="20")
    ap.add_argument("--cap", default="0.5")
    ap.add_argument("--w", default="0.5")
    a = ap.parse_args()
    os.environ["MEM_SEM"] = "0"
    run(NAT[0][1])  # 预热，别把首次调用的开销算进 A 组
    A = evaluate("基线 字面")
    os.environ["MEM_SEM"] = "1"
    os.environ["MEM_SEM_K"] = a.k
    os.environ["MEM_SEM_CAP"] = a.cap
    os.environ["MEM_SEM_W"] = a.w
    B = evaluate(f"并语义 k={a.k} cap={a.cap} w={a.w}")
    diff(A["nat"], B["nat"], "nat")
    diff(A["kw"], B["kw"], "kw")


if __name__ == "__main__":
    main()
