# -*- coding: utf-8 -*-
"""按学霸晏 23:40 两单改 mem.py：①抽词碎片 + FTS 特殊字符；②explain 暴露 idx=。

回滚：MEM_FB_CLEAN=0 时逐字回到改前（包引号与去标点都不做）。
"""
import pathlib

p = pathlib.Path(r"C:/Users/Administrator/.dsh/memory/mem.py")
s = p.read_text(encoding="utf-8")
n = 0


def rep(old, new, count=1):
    global s, n
    assert old in s, "anchor miss: " + old[:60]
    s = s.replace(old, new, count)
    n += count


# ---- 目标 1：抽词碎片 + FTS 语法字符 -------------------------------------
rep(
    "def fallback_terms(q, k=4, long_q=False):",
    '''_PUNCT = "，。、：；！？“”‘’\\"'（）()《》〈〉【】[]{}…—–-·~`|\\\\/*+=<>.,:;!?\\u3000"

_FTS_SPECIAL = set(':-*"()^')


def _ftsq(t):
    """把可能被 FTS5 当语法的查询包成短语。

    `03:30` 会被读成「列 03 等于 30」→ `no such column: 03`；
    `sdk-protocol` 里的 `-` 是取反符。都不是检索错误，是查询写错了。
    `MEM_FB_CLEAN=0` 时原样返回（逐字回滚）。
    """
    t = (t or "").strip()
    if not t or os.environ.get("MEM_FB_CLEAN", "1") == "0":
        return t
    if any(ch in _FTS_SPECIAL for ch in t) and " " not in t:
        return '"' + t.replace('"', '""') + '"'
    return t


def fallback_terms(q, k=4, long_q=False):''',
)

rep(
    '''    for g in grams:
        if any(ch in g for ch in "的了着是把被给很都还又呀吗呢"):''',
    '''    clean = os.environ.get("MEM_FB_CLEAN", "1") != "0"
    for g in grams:
        if clean:
            # 首尾标点必须先削掉：`，值不值` / `钱，` 这类碎片查 FTS 命中一堆无关条目，
            # 而它们只是原文里的逗号被 n-gram 切进来了。
            g = g.strip(_PUNCT)
            if len(g) < 2 or not any(ch.isalnum() for ch in g):
                continue
        if any(ch in g for ch in "的了着是把被给很都还又呀吗呢"):''',
)

rep(
    'n = c.execute("select count(*) from mem_fts where mem_fts match ?", (g,)).fetchone()[0]',
    'n = c.execute("select count(*) from mem_fts where mem_fts match ?", (_ftsq(g),)).fetchone()[0]',
)

rep("                (q, pool),", "                (_ftsq(q), pool),")
rep("                        (term, depth),", "                        (_ftsq(term), depth),")
rep("                    (term, max(limit, 4)),", "                    (_ftsq(term), max(limit, 4)),", 2)

# ---- 目标 2：explain 暴露 idx=（静默降级必须留痕） -----------------------
rep(
    '    if os.environ.get("MEM_SEM", "0") == "1" and q:',
    '    sem_sim, sem_state = {}, "off"\n    if os.environ.get("MEM_SEM", "0") == "1" and q:',
)

rep(
    "                sim = {m: float(s) for m, s in sem_pairs}",
    '                sim = {m: float(s) for m, s in sem_pairs}\n                sem_sim, sem_state = dict(sim), "faiss"',
)

rep(
    '            sys.stderr.write("[mem] sem skipped: %s\\n" % exc)',
    '            sem_state = "skipped: %s" % exc\n            sys.stderr.write("[mem] sem skipped: %s\\n" % exc)',
)

rep(
    '''        print("[explain] score = (base × kind × rec + bonus) × fb × conf × short × old")''',
    '''        print("[explain] score = (base × kind × rec + bonus) × fb × conf × short × old")
        # 静默降级的留痕口：idx= 有值才说明语义候选真的并进来了。
        print("[explain] idx=%s sem_merged=%d" % (sem_state, len(sem_sim)))''',
)

p.write_text(s, encoding="utf-8")
print("patched", n, "sites")
