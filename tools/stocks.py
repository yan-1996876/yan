#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""股票日线落库 + 查询（腾讯源，raw 不复权 + hfq 后复权另表）

用法：
  py.cmd stocks.py update [600519 000001 ...]     # 增量更新不复权价；不给代码就用默认自选
  py.cmd stocks.py update --all                   # 更新库里已有的全部代码
  py.cmd stocks.py adj [600519 ...] [--force]     # 补/更新后复权表（hfq）
  py.cmd stocks.py query 600519 [--start 2024-01-01] [--end 2024-12-31] [--limit 20] [--adj hfq]
  py.cmd stocks.py verify 600519 [--n 3] [--adj]  # 回源核对 n 行，不一致行数须为 0
  py.cmd stocks.py report [600519 ...] [--md 路径] # 出表：代码/市值/现价/理由/止损，默认写 data/stocks-report.md
py.cmd stocks.py check  [600519 ...] [--n 3]     # 收盘后一条命令：update→adj→verify(raw+hfq)→report，任一步错 rc=1
  py.cmd stocks.py list                           # 库里有哪些代码、各多少行、最新日期

数据口径（写死，别猜）：
  - raw 表 daily：腾讯 fqkline 不带复权后缀 => 不复权原始价。历史价不因分红送转变化，
    增量更新安全。vol 单位＝手（100 股）。数组顺序 [date, open, close, high, low, vol]。
  - 后复权另存表 hfq，不动 daily 的 raw。为什么不用「factor = hfq/raw」一列因子：
    实测腾讯的 hfq 与 raw 不是严格乘法关系（茅台 2024-06 同一窗口内 close 比值
    6.26→6.48 逐日漂，同一天 open/close 的比值也差到 0.5%），一列因子乘回 OHLC 会把
    open/high/low 都算歪。直接存 hfq 四条价才是最稳的。
  - 前复权（qfq）也不能用 qfq/raw 求因子：茅台 2006 年 qfq 是负数（现金分红累加超过原价），
    是仿射调整不是乘法。所以复权只认 hfq 原序列。
  - hfq 是派生数据：新分红会重算整段，所以 `adj` 按缺失区间补、`--force` 整只重拉。
"""
import json
import os
import sqlite3
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta

DB = os.path.expanduser(r"~/.dsh/data/stocks.db")
API = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
QUOTE_API = "https://qt.gtimg.cn/q="
REPORT_MD = os.path.expanduser(r"~/.dsh/data/stocks-report.md")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
DEFAULT = ["sh600519", "sz000001", "sh601318", "sz300750", "sh510300"]

DDL = """
CREATE TABLE IF NOT EXISTS daily (
  code TEXT NOT NULL,
  date TEXT NOT NULL,
  open REAL, high REAL, low REAL, close REAL, vol REAL,
  PRIMARY KEY (code, date)
);
CREATE INDEX IF NOT EXISTS idx_daily_code_date ON daily(code, date);
CREATE TABLE IF NOT EXISTS hfq (
  code TEXT NOT NULL,
  date TEXT NOT NULL,
  open REAL, high REAL, low REAL, close REAL,
  PRIMARY KEY (code, date)
);
CREATE INDEX IF NOT EXISTS idx_hfq_code_date ON hfq(code, date);
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
"""


def norm(code):
    c = code.strip().lower()
    if c.startswith(("sh", "sz", "bj")):
        return c
    if not c.isdigit() or len(c) != 6:
        raise SystemExit("看不懂的代码：%s（要 600519 / sh600519 这种）" % code)
    if c[0] in "569":
        return "sh" + c
    if c[0] in "0123":
        return "sz" + c
    if c[0] in "48":
        return "bj" + c
    raise SystemExit("不知道该归哪个市场：%s" % code)


def conn():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB)
    c.executescript(DDL)
    return c


def _get(code, start, end, fq="bfq"):
    """单次请求，最多 640 根；腾讯会忽略过宽的 start、只给 end 前最近 640 根。"""
    q = "%s,day,%s,%s,640,%s" % (code, start, end, fq)
    url = API + "?param=" + urllib.parse.quote(q)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://gu.qq.com/"})
    raw = urllib.request.urlopen(req, timeout=20).read().decode("utf-8")
    js = json.loads(raw)
    if js.get("code") != 0:
        raise RuntimeError("接口返回 code=%s msg=%s" % (js.get("code"), js.get("msg")))
    node = js["data"].get(code) or {}
    key = {"bfq": "day", "qfq": "qfqday", "hfq": "hfqday"}[fq]
    rows = node.get(key) or []
    # 数组顺序：[date, open, close, high, low, vol] → 本脚本统一成 date,open,high,low,close,vol
    return [(r[0], float(r[1]), float(r[3]), float(r[4]), float(r[2]), float(r[5]))
            for r in rows]


def fetch(code, start, end, fq="bfq"):
    """按日期升序返回 [(date, open, high, low, close[, vol]), ...]。
    往前翻页：腾讯一次最多 640 根，把 end 挪到最早那根的前一天继续要。"""
    got = {}
    cur_end = end
    for _ in range(60):
        rows = _get(code, start, cur_end, fq)
        if not rows:
            break
        for r in rows:
            got[r[0]] = r
        oldest = rows[0][0]
        if oldest <= start:
            break
        cur_end = (datetime.strptime(oldest, "%Y-%m-%d").date() - timedelta(days=1)).isoformat()
        time.sleep(0.35)
    return [got[d] for d in sorted(got)]


def update(codes, force_start=None):
    """增量更新。**最后一天永远重拉一次**：盘中跑过一次的话，那根 K 只有半天，
    收盘后再跑必须用完整数据覆盖它（2026-11-25 实测：12:05 存的茅台高点 1467，
    收盘真值 1480，旧逻辑「已是最新」直接跳过，错一整天）。"""
    c = conn()
    today = date.today().isoformat()
    for code in codes:
        last = c.execute("SELECT MAX(date) FROM daily WHERE code=?", (code,)).fetchone()[0]
        if force_start:
            start, floor = force_start, None
        elif last:
            start, floor = last, last  # 从最后一天重拉，含这一天
        else:
            start, floor = "1990-01-01", None
        if start > today:
            print("%s 已是最新（%s）" % (code, last))
            continue
        rows = fetch(code, start, today)
        rows = [r for r in rows if floor is None or r[0] >= floor]  # 接口会回带旧行，这里滤掉
        if not rows:
            print("%s 无新数据（从 %s 起）" % (code, start))
            continue
        c.executemany(
            "INSERT INTO daily(code,date,open,high,low,close,vol) VALUES(?,?,?,?,?,?,?) "
            "ON CONFLICT(code,date) DO UPDATE SET open=excluded.open, high=excluded.high, "
            "low=excluded.low, close=excluded.close, vol=excluded.vol",
            [(code,) + r for r in rows])
        c.execute("INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                  ("last_update:" + code, datetime.now().isoformat(timespec="seconds")))
        c.commit()
        print("%s +%d 行  %s → %s" % (code, len(rows), rows[0][0], rows[-1][0]))
        time.sleep(0.35)
    c.close()


def adj(codes, force=False):
    """补后复权表 hfq。force=True 整只重拉；否则只补 daily 有、hfq 缺的日期区间。"""
    c = conn()
    today = date.today().isoformat()
    for code in codes:
        if force:
            start = c.execute("SELECT MIN(date) FROM daily WHERE code=?", (code,)).fetchone()[0]
        else:
            start = c.execute(
                "SELECT MIN(d.date) FROM daily d LEFT JOIN hfq h ON h.code=d.code AND h.date=d.date "
                "WHERE d.code=? AND h.date IS NULL", (code,)).fetchone()[0]
        if not start:
            print("%s 没有缺 hfq 的行（--force 可整只重拉）" % code)
            continue
        end = c.execute("SELECT MAX(date) FROM daily WHERE code=?", (code,)).fetchone()[0] or today
        rows = fetch(code, start, end, "hfq")
        if not rows:
            print("%s 源里没有 hfq 数据" % code)
            continue
        c.executemany(
            "INSERT INTO hfq(code,date,open,high,low,close) VALUES(?,?,?,?,?,?) "
            "ON CONFLICT(code,date) DO UPDATE SET open=excluded.open, high=excluded.high, "
            "low=excluded.low, close=excluded.close",
            [(code,) + r[:5] for r in rows])
        c.execute("INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",
                  ("adj_update:" + code, datetime.now().isoformat(timespec="seconds")))
        c.commit()
        # 报告：除权跳格处 raw 的假跳空 vs hfq 的正常波动
        raw = {r[0]: r for r in c.execute(
            "SELECT date,open,high,low,close,vol FROM daily WHERE code=? AND date BETWEEN ? AND ?",
            (code, start, end))}
        worst = []
        prev = None
        for r in rows:
            if r[0] in raw:
                if prev is not None and prev[0]:
                    worst.append((r[4] / prev[0] - 1, r[0], raw[r[0]][4] / prev[1] - 1))
                prev = (r[4], raw[r[0]][4])
        worst.sort()
        print("%s 补 hfq %d 行  %s → %s" % (code, len(rows), rows[0][0], rows[-1][0]))
        if worst:
            w = worst[0]
            print("  hfq 最大单日跌幅 %.2f%% @ %s（同日 raw %.2f%%）" % (w[0] * 100, w[1], w[2] * 100))
        print("  hfq 首/末 close = %.3f / %.3f（raw %.3f / %.3f）"
              % (rows[0][4], rows[-1][4], raw[rows[0][0]][4], raw[rows[-1][0]][4]))
        time.sleep(0.35)
    c.close()


def _pick(kw, key):
    return kw.get(key)


def query(code, start=None, end=None, limit=None, adj_mode=None):
    c = conn()
    if adj_mode == "hfq":
        cols = "d.date, h.open, h.high, h.low, h.close, d.vol"
        frm = "daily d JOIN hfq h ON h.code=d.code AND h.date=d.date"
        dcol = "d.date"
    else:
        cols = "date,open,high,low,close,vol"
        frm = "daily"
        dcol = "date"
    sql = "SELECT %s FROM %s WHERE %s=?" % (cols, frm, "d.code" if adj_mode == "hfq" else "code")
    a = [code]
    if start:
        sql += " AND %s>=?" % dcol; a.append(start)
    if end:
        sql += " AND %s<=?" % dcol; a.append(end)
    sql += " ORDER BY " + dcol
    if limit:
        sql += " DESC LIMIT ?"; a.append(limit)
    rows = c.execute(sql, a).fetchall()
    if limit:
        rows.reverse()
    if not rows:
        print("%s 在 %s ~ %s 没有数据（--adj hfq 时先跑 adj）" % (code, start or "…", end or "…"))
        return 1
    print("%-10s %10s %10s %10s %10s %12s" % ("date", "open", "high", "low", "close", "vol"))
    for r in rows:
        print("%-10s %10.3f %10.3f %10.3f %10.3f %12.0f" % r[:6])
    print("# %d 行%s" % (len(rows), "（后复权）" if adj_mode == "hfq" else ""))
    c.close()
    return 0


def verify(code, n=3, adj_mode=False):
    c = conn()
    table = "hfq" if adj_mode else "daily"
    cols = "date,open,high,low,close" if adj_mode else "date,open,high,low,close,vol"
    rows = c.execute("SELECT %s FROM %s WHERE code=? ORDER BY date DESC LIMIT ?" % (cols, table),
                     (code, n)).fetchall()
    if not rows:
        print("库里没有 %s 的%s数据" % (code, "后复权" if adj_mode else ""))
        return 1
    rows.reverse()
    src = fetch(code, rows[0][0], rows[-1][0], "hfq" if adj_mode else "bfq")
    smap = {r[0]: r for r in src}
    bad = 0
    for r in rows:
        s = smap.get(r[0])
        if not s:
            print("MISS  %s 源里没有" % r[0]); bad += 1; continue
        diff = max(abs(r[i] - s[i]) for i in range(1, 5))
        ok = diff < 1e-6
        if not ok:
            bad += 1
        print("%-4s %s  db=(%.3f %.3f %.3f %.3f)  src=(%.3f %.3f %.3f %.3f)  maxdiff=%.6f"
              % ("OK" if ok else "BAD", r[0], r[1], r[2], r[3], r[4],
                 s[1], s[2], s[3], s[4], diff))
    print("不一致行数 = %d / %d" % (bad, len(rows)))
    c.close()
    return 0 if bad == 0 else 2


def _disp_w(s):
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in s)


def _pad(s, width, right=False):
    gap = width - _disp_w(s)
    if gap <= 0:
        return s
    return (" " * gap + s) if right else (s + " " * gap)


def quote(codes):
    """腾讯实时行情：名称/现价/涨跌幅/总市值(亿)。取不到抛异常，由调用方兜底。"""
    url = QUOTE_API + ",".join(codes)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://gu.qq.com/"})
    txt = urllib.request.urlopen(req, timeout=10).read().decode("gbk", "replace")
    out = {}
    for line in txt.split(";"):
        line = line.strip()
        if "=" not in line:
            continue
        head, val = line.split("=", 1)
        f = val.strip().strip('"').split("~")
        if len(f) < 46:
            continue
        code = head.replace("v_", "").strip()
        try:
            out[code] = {"name": f[1], "price": float(f[3] or 0),
                         "pct": float(f[32] or 0), "mcap": float(f[45] or 0)}
        except ValueError:
            continue
    return out


def _ma(vals, n):
    return sum(vals[-n:]) / n if len(vals) >= n else None


def report(codes, md_path=REPORT_MD):
    """B3 出表：代码/市值/现价/理由/止损。理由与止损都按日线机械算，不是推荐。"""
    c = conn()
    try:
        qt = quote(codes)
    except Exception as e:  # 网络断了也要能出表，市值留空
        qt = {}
        print("!! 实时行情取不到（%s），市值列留空" % e, file=sys.stderr)
    data = []
    for code in codes:
        raw = c.execute("SELECT date,close FROM daily WHERE code=? ORDER BY date",
                        (code,)).fetchall()
        if not raw:
            print("库里没有 %s（先 update）" % code, file=sys.stderr)
            continue
        adj = c.execute("SELECT d.date, d.close, h.close FROM daily d JOIN hfq h "
                        "ON h.code=d.code AND h.date=d.date WHERE d.code=? ORDER BY d.date",
                        (code,)).fetchall()
        # 技术面用后复权（除权点不产生假跳空）；hfq 缺行时退回 raw
        src = adj if len(adj) > 60 else [(r[0], r[1], r[1]) for r in raw]
        series = [r[2] for r in src]
        last_close = raw[-1][1]
        ratio = last_close / series[-1] if series[-1] else 1.0
        ma20, ma60 = _ma(series, 20), _ma(series, 60)
        stop = min(series[-20:]) * 0.99 * ratio
        r20 = series[-1] / series[-21] - 1 if len(series) > 20 else 0.0
        r60 = series[-1] / series[-61] - 1 if len(series) > 60 else 0.0
        if ma20 and ma60 and series[-1] > ma20 > ma60:
            trend = "多头"
        elif ma20 and ma60 and series[-1] < ma20 < ma60:
            trend = "空头"
        else:
            trend = "震荡"
        info = qt.get(code)
        data.append({"code": code, "name": info["name"] if info else code,
                     "date": raw[-1][0], "close": last_close,
                     "mcap": info["mcap"] if info else None,
                     "reason": "%s·20日%+.1f%%·60日%+.1f%%" % (trend, r20 * 100, r60 * 100),
                     "stop": stop})
    c.close()
    if not data:
        print("没有可出的行")
        return 1
    date = data[0]["date"]
    # 盘中跑 update 时今天那根 K 只是半天的，不能标「收盘」（2026-11-25 12:00 抓到）
    now = datetime.now()
    label = "收盘" if (date != now.strftime("%Y-%m-%d") or now.hour >= 15) else "盘中（未收盘）"
    lines = ["股票出表 · 数据截至 %s %s（总市值=腾讯行情）" % (date, label),
             "%s %s %s %s %s %s" % (_pad("代码", 9), _pad("名称", 20), _pad("总市值(亿)", 11, True),
                                    _pad("现价", 9, True), _pad("理由", 30), _pad("止损", 9, True))]
    for d in data:
        mcap = "—" if d["mcap"] is None else "%.0f" % d["mcap"]
        lines.append("%s %s %s %s %s %s" % (
            _pad(d["code"], 9), _pad(d["name"], 20), _pad(mcap, 11, True),
            _pad("%.3f" % d["close"], 9, True), _pad(d["reason"], 30),
            _pad("%.2f" % d["stop"], 9, True)))
    lines.append("理由=后复权(hfq)均线+动量机械判断，不是推荐；止损=近20日最低×0.99 折回不复权价")
    lines.append("表已写 %s" % md_path)

    md = ["# 股票出表 · %s %s" % (date, label), "",
          "| 代码 | 名称 | 总市值(亿) | 现价 | 理由 | 止损 |",
          "| --- | --- | ---: | ---: | --- | ---: |"]
    for d in data:
        mcap = "—" if d["mcap"] is None else "%.0f" % d["mcap"]
        md.append("| %s | %s | %s | %.3f | %s | %.2f |"
                  % (d["code"], d["name"], mcap, d["close"], d["reason"], d["stop"]))
    md += ["", "> 理由=后复权(hfq)均线+动量机械判断，不是推荐；止损=近20日最低×0.99 折回不复权价。生成 %s"
           % datetime.now().strftime("%Y-%m-%d %H:%M")]
    os.makedirs(os.path.dirname(md_path), exist_ok=True)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(lines))
    return 0


def check(codes, n=3, md_path=REPORT_MD):
    """收盘后自检一条命令：update → adj → verify(raw+hfq) → report。
    2026-11-25 两个洞都是「自检漏了一步」：半天 K 没重拉、hfq 停更三天只 verify raw。
    把顺序做进代码，任一步不一致返回 rc=1，不靠人记。"""
    print("== 1/4 update ==")
    update(codes)
    print("== 2/4 adj ==")
    adj(codes)
    print("== 3/4 verify ==")
    fails = 0
    c = conn()
    today = date.today()
    for code in codes:
        print("-- %s raw" % code)
        if verify(code, n) != 0:
            fails += 1
        print("-- %s hfq" % code)
        if verify(code, n, True) != 0:
            fails += 1
        dmax = c.execute("SELECT MAX(date) FROM daily WHERE code=?", (code,)).fetchone()[0]
        hmax = c.execute("SELECT MAX(date) FROM hfq WHERE code=?", (code,)).fetchone()[0]
        miss = c.execute("SELECT COUNT(*) FROM daily d LEFT JOIN hfq h "
                         "ON h.code=d.code AND h.date=d.date "
                         "WHERE d.code=? AND h.date IS NULL", (code,)).fetchone()[0]
        ok = (hmax == dmax and miss == 0)
        print("   hfq 最新=%s raw 最新=%s 缺行=%d  %s"
              % (hmax, dmax, miss, "OK" if ok else "STALE"))
        if not ok:
            fails += 1
        age = (today - datetime.strptime(dmax, "%Y-%m-%d").date()).days if dmax else 999
        if age > 10:
            print("   !! 最新 K 已是 %d 天前（%s），数据可能断更" % (age, dmax))
            fails += 1
        elif age > 5:
            print("   ?? 最新 K 是 %d 天前（%s），长假或断更，自己确认" % (age, dmax))
    c.close()
    print("== 4/4 report ==")
    if md_path == REPORT_MD and list(codes) != list(DEFAULT):
        # 只查一只时别覆盖五只的正式表（2026-11-25 23:07 踩过：check 600519 把报告写成一行）
        md_path = os.path.join(os.path.dirname(REPORT_MD), "stocks-report-partial.md")
    rc = report(codes, md_path)
    if rc != 0:
        fails += 1
    print("== check %s：%s ==" % ("/".join(codes), "PASS" if fails == 0 else "FAIL(%d)" % fails))
    return 0 if fails == 0 else 1


def show_list():
    c = conn()
    for code, n, a, b in c.execute("SELECT code,COUNT(*),MIN(date),MAX(date) FROM daily GROUP BY code ORDER BY code"):
        hn = c.execute("SELECT COUNT(*) FROM hfq WHERE code=?", (code,)).fetchone()[0]
        print("%-10s %6d 行  %s → %s  hfq %d 行" % (code, n, a, b, hn))
    c.close()


def main(argv):
    if not argv:
        print(__doc__); return 1
    cmd = argv[0]
    rest = argv[1:]
    if cmd == "update":
        start = None
        if "--start" in rest:
            i = rest.index("--start"); start = rest[i + 1]; del rest[i:i + 2]
        if "--all" in rest:
            c = conn(); codes = [r[0] for r in c.execute("SELECT DISTINCT code FROM daily ORDER BY code")]; c.close()
        else:
            codes = [norm(x) for x in rest if not x.startswith("--")] or DEFAULT
        update(codes, start); return 0
    if cmd == "query":
        if not rest:
            print("要一个代码"); return 1
        code = norm(rest[0]); kw = {}
        args = rest[1:]
        for i, x in enumerate(args):
            if x.startswith("--"):
                kw[x[2:]] = args[i + 1] if i + 1 < len(args) else None
        mode = kw.get("adj")
        if mode not in (None, "hfq"):
            raise SystemExit("--adj 只认 hfq")
        return query(code, kw.get("start"), kw.get("end"),
                     int(kw["limit"]) if kw.get("limit") else None, mode)
    if cmd == "adj":
        force = "--force" in rest
        codes = [norm(x) for x in rest if not x.startswith("--")] or DEFAULT
        adj(codes, force); return 0
    if cmd == "verify":
        code = norm(rest[0]); n = 3
        if "--n" in rest:
            n = int(rest[rest.index("--n") + 1])
        return verify(code, n, "--adj" in rest)
    if cmd == "report":
        md_path = REPORT_MD
        if "--md" in rest:
            i = rest.index("--md")
            md_path = rest[i + 1]
            del rest[i:i + 2]
        codes = [norm(x) for x in rest if not x.startswith("--")] or DEFAULT
        return report(codes, md_path)
    if cmd == "check":
        n = 3; md_path = REPORT_MD
        if "--n" in rest:
            i = rest.index("--n"); n = int(rest[i + 1]); del rest[i:i + 2]
        if "--md" in rest:
            i = rest.index("--md"); md_path = rest[i + 1]; del rest[i:i + 2]
        codes = [norm(x) for x in rest if not x.startswith("--")] or DEFAULT
        return check(codes, n, md_path)
    if cmd == "list":
        show_list(); return 0
    print(__doc__); return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
