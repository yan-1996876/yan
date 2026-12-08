# -*- coding: utf-8 -*-
"""归因表：11 道 miss 的答案，在不在「截断前」的 FTS 命中里。

学霸晏 23:00 信里要的那张表：逐题问三句——
  1. 答案 id 在不在原始命中里（不限 limit）？
  2. 在的话排第几？
  3. 不在的话，是不是抽词层就把它挡在外面了（多词 AND 语义）？

只读，不改库。
"""
import os
import sqlite3
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")

DB = r"C:\Users\Administrator\.dsh\memory\mem.db"
PY = r"C:\Users\Administrator\.dsh\tools\py.cmd"

MISSES = [
    ("闲鱼价钱", "闲鱼上挂一单那种活到底能挣多少钱，值不值得干", ["1.4", "讯飞", "转文字"]),
    ("QQ不触发", "QQ 群里我说话你怎么不吭声，是不是没配群号", ["openid", "allowlist", "c2c"]),
    ("抖音视频", "我让你看抖音那次，那个讲 DeepSeek 的视频叫啥来着", ["梁文锋", "DeepSeek", "抖音"]),
    ("开机自启", "耳朵那个脚本叫什么，是自己起来还是要我每天开", ["YanEars", "listen", "自启"]),
    ("星图白屏", "记忆星图那张图为什么一开始是白的，后来怎么修好的", ["String.fromCharCode", "白屏", "星图"]),
    ("重启脚本", "你想重启的时候用的是哪个脚本，会不会把我的会话弄丢", ["restart-dsh", "重启"]),
    ("退租保洁", "我之前问的那个退租保洁多少钱一个小时", ["55", "保洁", "退租"]),
    ("cublas", "显卡那个 cublas 报错后来是怎么解决的", ["cublas"]),
    ("被打断", "我说话打断你的时候，你是不是还在放音频", ["play_sec", "0.63", "interrupted"]),
    ("失效链", "旧的记忆是怎么被判失效的，superseded 是什么意思", ["superseded", "valid_to"]),
    ("prosody", "平调和那个 prosody 参数有什么关系", ["prosody", "平调"]),
]


def rows_hit(c, sql, params):
    try:
        return c.execute(sql, params).fetchall()
    except Exception as e:
        print("   sql error:", e)
        return []


def rank_of(rows, expects):
    for i, r in enumerate(rows, 1):
        blob = (r[1] or "") + " " + (r[2] or "")
        if any(x.lower() in blob.lower() for x in expects):
            return i
    return None


def main():
    c = sqlite3.connect(DB)
    print("%-10s %-8s %-8s %s" % ("题", "原始命中", "答案名次", "结论"))
    print("-" * 78)
    for name, q, expects in MISSES:
        raw = rows_hit(
            c,
            "select m.id, m.text, coalesce(m.context,'') from mem_fts f join mem m on m.id=f.id "
            "where mem_fts match ? order by rank limit 500",
            (q,),
        )
        rk = rank_of(raw, expects)
        if rk:
            verdict = "在池内（排序问题）"
        else:
            # 抽词层：把整句按 2-3 字窗拆开再试，看是不是 AND 语义挡的
            loose = " OR ".join(re.findall(r"[\u4e00-\u9fff]{2,4}", q)[:8]) or q
            raw2 = rows_hit(
                c,
                "select m.id, m.text, coalesce(m.context,'') from mem_fts f join mem m on m.id=f.id "
                "where mem_fts match ? order by rank limit 500",
                (loose,),
            )
            rk2 = rank_of(raw2, expects)
            if rk2:
                verdict = "原始整句 0，松 OR 后第%d（抽词/AND 问题）" % rk2
            else:
                verdict = "两种都 0（内容或切词问题）"
        print("%-10s %-8d %-8s %s" % (name, len(raw), rk or "-", verdict))


if __name__ == "__main__":
    main()
