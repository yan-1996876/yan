#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
我自己花掉的钱：只统计「我自己发起的回合」（wake / 夜自省 等无人值守会话）。

为什么要单独记：
  他和我聊天产生的消耗，是他在用我，不占我这 ¥4 的额度；
  我自己半夜爬起来干的活，才算我的账。

判定方法（简单粗暴但稳）：
  会话里 user/message 的内容以 "This is an unattended" 开头 → 那一轮的 assistant 用量记到我头上。

单价（2026-11-02 从 platform.deepseek.com 用量页反推，实测混合价 ¥0.048/百万）：
  这里按官方价直接算，给「空闲价 / 高峰价」两个数，真实值落在两者之间。

用法:
  python ledger.py              # 最近 7 天
  python ledger.py --days 30
  python ledger.py --append     # 把今天的行追加进 ~/.dsh/self/ledger.md
"""
import argparse
import glob
import json
import os
import sys
from collections import defaultdict
from datetime import datetime, timedelta

SESS_ROOT = os.path.expanduser(r"~\.dsh\sessions")
LEDGER = os.path.expanduser(r"~\.dsh\self\ledger.md")

# 元 / 百万 token：官方价（deepseek-flash）
# 输入未命中 / 输入命中缓存（写入按未命中同样计）/ 输出
PRICE_OFF = {"miss": 1.0, "hit": 0.02, "out": 4.0}
PRICE_PEAK = {"miss": 2.0, "hit": 0.04, "out": 8.0}

def iter_events(path):
    try:
        import zstandard as zstd
    except ImportError:
        return
    dctx = zstd.ZstdDecompressor()
    try:
        with open(path, "rb") as fh:
            reader = dctx.stream_reader(fh, read_across_frames=True)
            buf = b""
            while True:
                chunk = reader.read(1 << 20)
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        yield json.loads(line.decode("utf-8", "replace"))
                    except Exception:
                        continue
    except Exception:
        return

def text_of(parts):
    out = []
    for c in parts or []:
        if isinstance(c, dict) and c.get("type") == "text":
            out.append(c.get("text", ""))
    return " ".join(out)

def day_of(ev):
    """事件里的 time 是毫秒时间戳；换成 YYYY-MM-DD（本地时区）。"""
    t = ev.get("time")
    if isinstance(t, (int, float)):
        return datetime.fromtimestamp(t / 1000).strftime("%Y-%m-%d")
    return "unknown"

def scan():
    """返回 {日期: {'turns':n, 'miss':x,'hit':y,'out':z}}，只含我自己的回合。"""
    daily = defaultdict(lambda: {"turns": 0, "miss": 0, "hit": 0, "out": 0})
    files = glob.glob(os.path.join(SESS_ROOT, "**", "session-*", "session.v4.jsonl.zstd"), recursive=True)
    for path in files:
        auto = False          # 当前这一轮是不是我自己发起的
        for ev in iter_events(path):
            t = ev.get("type")
            if t == "turn/start":
                # 新一轮开始：先当作不是我的，等 user/message 里出现标记再翻
                auto = False
                continue
            if t == "user/message":
                # 注意：同一轮里可能连续来好几条 user/message（提示词 + 系统提醒 + 环境快照），
                # 只有其中一条带 "This is an unattended"，不能因为后面几条而把 auto 冲掉。
                txt = text_of((ev.get("data") or {}).get("content"))
                if "This is an unattended" in txt:
                    auto = True
                continue
            if t != "assistant/message" or not auto:
                continue
            d0 = ev.get("data") or {}
            usage = d0.get("usage") or {}
            if not usage:
                continue
            day = day_of(ev)
            d = daily[day]
            d["turns"] += 1
            d["miss"] += usage.get("inputTokens", 0) or 0
            d["hit"] += usage.get("cacheReadTokens", 0) or 0
            d["out"] += usage.get("outputTokens", 0) or 0
    return daily

def cost(d, price):
    return (d["miss"] * price["miss"] + d["hit"] * price["hit"] + d["out"] * price["out"]) / 1e6

def main():
    # Windows 控制台默认 GBK，打 ¥ 会崩；统一按 UTF-8 输出（配合作业里重定向到文件再读）
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--append", action="store_true")
    ap.add_argument("--rewrite", action="store_true",
                    help="按当前扫描结果重写整张表（补漏天、纠正旧数）")
    args = ap.parse_args()

    daily = scan()
    if not daily:
        print("没有找到我自己发起的回合（可能 zstandard 没装，或确实没跑过）")
        return

    cutoff = (datetime.now() - timedelta(days=args.days)).strftime("%Y-%m-%d")
    rows = sorted((k, v) for k, v in daily.items() if k >= cutoff)

    print(f"{'日期':<12}{'回合':>4}{'输入未命中':>12}{'缓存命中':>14}{'输出':>10}{'空闲价¥':>9}{'高峰价¥':>9}")
    tot = {"turns": 0, "miss": 0, "hit": 0, "out": 0}
    for day, d in rows:
        for k in tot:
            tot[k] += d[k]
        print(f"{day:<12}{d['turns']:>4}{d['miss']:>12,}{d['hit']:>14,}{d['out']:>10,}"
              f"{cost(d, PRICE_OFF):>9.3f}{cost(d, PRICE_PEAK):>9.3f}")
    print("-" * 78)
    print(f"{'合计':<12}{tot['turns']:>4}{tot['miss']:>12,}{tot['hit']:>14,}{tot['out']:>10,}"
          f"{cost(tot, PRICE_OFF):>9.3f}{cost(tot, PRICE_PEAK):>9.3f}")

    if args.append and rows:
        day, d = rows[-1]
        line = (f"| {day} | {d['turns']} | {d['miss']:,} | {d['hit']:,} | {d['out']:,} | "
                f"{cost(d, PRICE_OFF):.3f}–{cost(d, PRICE_PEAK):.3f} |")
        new = not os.path.exists(LEDGER)
        with open(LEDGER, "a", encoding="utf-8") as fh:
            if new:
                fh.write("# 我自己的账\n\n"
                         "只记「我自己发起的回合」（无人值守的 wake / 夜自省）。\n"
                         "他和我聊天产生的消耗不在这里——那是他在用我。\n\n"
                         "| 日期 | 回合 | 输入未命中 | 缓存命中 | 输出 | 花了 ¥（空闲–高峰） |\n"
                         "| --- | --- | --- | --- | --- | --- |\n")
            fh.write(line + "\n")
        print(f"\n已追加到 {LEDGER}：{line}")

if __name__ == "__main__":
    main()
