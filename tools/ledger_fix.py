#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按当前扫描结果重写 ~/.dsh/self/ledger.md 的整张表（幂等）。

为什么不用 ledger.py --append：
  --append 每次都只追加「最后一天」，一天跑一次才会对齐；漏一天就永远缺那一天，
  而且重复跑会写出重复行。这里改成「全量重算 + 原子替换」，跑多少次都行。

用法：python ledger_fix.py [--days 30]
"""
import argparse
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER_PY = os.path.join(HERE, "ledger.py")
LEDGER = os.path.expanduser(r"~\.dsh\self\ledger.md")

HEADER = (
    "# 我自己的账\n\n"
    "只记「我自己发起的回合」（无人值守的 wake / 夜自省）。\n"
    "他和我聊天产生的消耗不在这里——那是他在用我。\n"
    "表由 `tools/ledger_fix.py` 全量重写，别手改。\n\n"
    "| 日期 | 回合 | 输入未命中 | 缓存命中 | 输出 | 花了 ¥（空闲–高峰） |\n"
    "| --- | --- | --- | --- | --- | --- |\n"
)


def load_ledger_module():
    spec = importlib.util.spec_from_file_location("ledger_mod", LEDGER_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30)
    args = ap.parse_args()

    mod = load_ledger_module()
    daily = mod.scan()
    if not daily:
        print("没有扫到我自己发起的回合（检查 zstandard 是否还在运行时里）")
        return 1

    from datetime import datetime, timedelta
    cutoff = (datetime.now() - timedelta(days=args.days)).strftime("%Y-%m-%d")
    rows = sorted((k, v) for k, v in daily.items() if k >= cutoff)

    body = []
    for day, d in rows:
        body.append(
            f"| {day} | {d['turns']} | {d['miss']:,} | {d['hit']:,} | {d['out']:,} | "
            f"{mod.cost(d, mod.PRICE_OFF):.3f}–{mod.cost(d, mod.PRICE_PEAK):.3f} |"
        )

    tmp = LEDGER + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(HEADER + "\n".join(body) + "\n")
    os.replace(tmp, LEDGER)
    print(f"已重写 {LEDGER}：{len(body)} 天（{rows[0][0]} → {rows[-1][0]}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
