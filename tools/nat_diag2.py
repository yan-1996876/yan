# -*- coding: utf-8 -*-
"""归因表 v2：整句在 trigram 下必然 0 命中（它是短语匹配），
所以真正决定候选的是 mem.py 的 fallback_terms + pull(term, 2)。

逐题回答三句：
  1. 整句原样命中几条？（预期全 0，用来证明「整句搜索」这层本来就不工作）
  2. 抽出的词里，答案出现在哪个词的第几名？（按 pull 现在的 limit=2，看够不够）
  3. 放宽到 top 50，答案在不在？
"""
import sys

sys.path.insert(0, r"C:\Users\Administrator\.dsh\memory")
import sqlite3

import mem

sys.stdout.reconfigure(encoding="utf-8")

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


def hit(rows, expects):
    for i, r in enumerate(rows, 1):
        blob = ((r[1] or "") + " " + (r[2] or "")).lower()
        if any(x.lower() in blob for x in expects):
            return i
    return None


def main():
    c = sqlite3.connect(mem.DB)
    print("%-10s %-6s %-12s %-12s %s" % ("题", "整句", "最近词/名次", "top50有吗", "抽出的词"))
    print("-" * 96)
    for name, q, expects in MISSES:
        raw = c.execute(
            "select m.id, m.text, coalesce(m.context,'') from mem_fts f join mem m on m.id=f.id "
            "where mem_fts match ? order by rank limit 50", (q,)).fetchall()
        raw_n = len(raw)
        terms = mem.fallback_terms(q, k=5, long_q=len(q) >= 10)
        best = None
        found50 = "-"
        for t in terms:
            rows = c.execute(
                "select m.id, m.text, coalesce(m.context,'') from mem_fts f join mem m on m.id=f.id "
                "where mem_fts match ? order by rank limit 50", (t,)).fetchall()
            k = hit(rows, expects)
            if k and (best is None or k < best[1]):
                best = (t, k)
            if found50 == "-" and k:
                found50 = "是(第%d)" % k
        print("%-10s %-6d %-12s %-12s %s" % (
            name, raw_n,
            ("%s#%d" % best) if best else "50 内无",
            found50,
            " ".join(terms[:5])))


if __name__ == "__main__":
    main()
