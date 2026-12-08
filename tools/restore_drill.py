#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""备份演练：按轮换挑一个 keep=7 里的旧包解到临时目录，跑四条断言；失败 rc≠0，结果追加到 DRILL.log。

轮换：读 DRILL.log 最后一条 kind=restore 的 zip=，挑名字排在它后面的下一个包；
到末尾就绕回最旧的。**不挑最新那个**（除非只剩一个包）——最新的下次会变成旧包。
`--pick` 只打印这次会解哪个包，不真解。

四条断言（全过 rc=0）：
  1. mem.db 能打开、pragma integrity_check = ok
  2. mem 行数 = mem_fts 行数，且 mem 行数 >= 1000
  3. mem_fts 搜 'dsh' 命中 >= 1（探针必须 >=3 字：trigram 对两字词恒为 0）
  4. 六个关键文件都在

退出码：0=过 / 1=断言失败 / 2=连 zip 或 mem.db 都拿不到。
日志一行：`YYYY-MM-DD HH:MM kind=restore rc=N zip=... integrity=... sync=... probe=... files=k/6
unzip=..s check=..s verify=..s total=..s handoff=n/a perm=n/a`
三段耗时分开记：unzip=解包，check=integrity+行数+探针，verify=六个关键文件；
handoff / perm（接管应用、拿权限）drill 里没有这两步，记 n/a，不假装量过。
health.py 的 drill.fresh / drill.result 读这一行（只认 kind=restore 与 rc=）。
"""
import sqlite3
import sys
import time
import zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(r"C:/Users/Administrator")
BACKUP = ROOT / ".dsh" / "backup"
DRILL_LOG = ROOT / ".dsh" / "self" / "health" / "DRILL.log"
FILES = [
    "dsh/AGENTS.md",
    "dsh/self/STATE.jsonl",
    "dsh/self/JOURNAL.md",
    "dsh/profiles/desktop/node_modules/@local/dsh-self-boot/index.js",
    "dsh/tools/backup.py",
    "dsh/memory/mem.py",
]

fails = []


def check(name, ok, value=""):
    print(("ok   " if ok else "FAIL ") + name + ((" " + value) if value else ""))
    if not ok:
        fails.append(name)
    return ok


def write_log(rc, fields):
    ts = time.strftime("%Y-%m-%d %H:%M")
    line = "%s kind=restore rc=%d %s" % (ts, rc, " ".join(fields))
    DRILL_LOG.parent.mkdir(parents=True, exist_ok=True)
    with DRILL_LOG.open("a", encoding="utf-8") as f:
        f.write(line.rstrip() + "\n")
        f.flush()
    print("log:", line.strip())


def last_drilled_zip():
    """DRILL.log 里最后一条 kind=restore 解的是哪个包；没有记录返回 None。"""
    if not DRILL_LOG.exists():
        return None
    try:
        lines = DRILL_LOG.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        return None
    last = None
    for ln in lines:
        if "kind=restore" not in ln:
            continue
        for tok in ln.split():
            if tok.startswith("zip=") and tok.endswith(".zip"):
                last = tok[4:]
    return last


def choose_zip(zips, last):
    """从 zips（按 mtime 升序）挑 last 之后的下一个；绕回最旧；跳过最新那个。

    last 已被 prune 掉、或排在所有包之后，都从最旧重新开始。
    只剩一个包时没得选，就是它。
    """
    if not zips:
        return None
    if len(zips) == 1:
        return zips[0]
    cand = None
    if last:
        for z in zips:
            if z.name > last:
                cand = z
                break
    if cand is None or cand.name == zips[-1].name:
        cand = zips[0]
    return cand


def main():
    zips = sorted(BACKUP.glob("dsh-*.zip"), key=lambda p: p.stat().st_mtime)
    if not zips:
        print("FAIL 没有 dsh-*.zip")
        if "--pick" in sys.argv[1:]:
            return 2
        write_log(2, ["zip=none"])
        return 2
    last = last_drilled_zip()
    z = choose_zip(zips, last)
    print("rotate: last=%s -> %s (共有 %d 个包)" % (last or "none", z.name, len(zips)))
    if "--pick" in sys.argv[1:]:
        return 0
    print("zip: %s %.1f MB" % (z.name, z.stat().st_size / 1048576))

    out = ROOT / "tmp" / ("restore-drill-" + time.strftime("%Y%m%d-%H%M%S"))
    t_all0 = time.perf_counter()
    t0 = time.perf_counter()
    try:
        out.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(z) as zf:
            zf.extractall(out)
    except Exception as e:
        t_unzip = time.perf_counter() - t0
        print("FAIL 解包: %s: %s" % (type(e).__name__, e))
        write_log(2, ["zip=%s" % z.name, "error=extract",
                      "unzip=%.1fs" % t_unzip, "check=n/a", "verify=n/a",
                      "handoff=n/a", "perm=n/a"])
        return 2
    t_unzip = time.perf_counter() - t0
    print("extracted ->", out, "(unzip %.1fs)" % t_unzip)

    mem = out / "dsh" / "memory" / "mem.db"
    if not check("mem.db-exists", mem.exists(), "%.1f MB" % (mem.stat().st_size / 1048576) if mem.exists() else ""):
        write_log(2, ["zip=%s" % z.name, "error=no-mem",
                      "unzip=%.1fs" % t_unzip, "check=n/a", "verify=n/a",
                      "handoff=n/a", "perm=n/a"])
        return 2

    t0 = time.perf_counter()
    con = sqlite3.connect(mem)
    con.row_factory = sqlite3.Row
    try:
        integrity = con.execute("pragma integrity_check").fetchone()[0]
        check("integrity", integrity == "ok", integrity)

        n = con.execute("select count(*) from mem").fetchone()[0]
        f = con.execute("select count(*) from mem_fts").fetchone()[0]
        check("rows-sync", n == f and n >= 1000, "mem=%d fts=%d" % (n, f))

        hits = con.execute(
            "select m.id from mem_fts f join mem m on m.id=f.id where mem_fts match ? limit 3",
            ("dsh",),
        ).fetchall()
        check("probe-dsh", len(hits) >= 1, "hits=%d" % len(hits))
    except Exception as e:
        t_check = time.perf_counter() - t0
        print("FAIL db: %s: %s" % (type(e).__name__, e))
        con.close()
        write_log(1, ["zip=%s" % z.name, "integrity=error", "error=db",
                      "unzip=%.1fs" % t_unzip, "check=%.1fs" % t_check,
                      "verify=n/a", "handoff=n/a", "perm=n/a"])
        return 1
    finally:
        try:
            con.close()
        except Exception:
            pass

    t_check = time.perf_counter() - t0

    t0 = time.perf_counter()
    present = 0
    for rel in FILES:
        ok = (out / rel).exists()
        present += 1 if ok else 0
        print(("ok   " if ok else "MISSING ") + rel)
    check("files", present == len(FILES), "%d/%d" % (present, len(FILES)))
    t_verify = time.perf_counter() - t0

    rc = 0 if not fails else 1
    fields = [
        "zip=%s" % z.name,
        "integrity=%s" % ("ok" if "integrity" not in fails else "FAIL"),
        "sync=%s" % ("1" if "rows-sync" not in fails else "0"),
        "probe=%d" % len(hits),
        "files=%d/%d" % (present, len(FILES)),
        "unzip=%.1fs" % t_unzip,
        "check=%.1fs" % t_check,
        "verify=%.1fs" % t_verify,
        "total=%.1fs" % (time.perf_counter() - t_all0),
        "handoff=n/a",
        "perm=n/a",
    ]
    if fails:
        fields.append("fails=" + ",".join(fails))
    write_log(rc, fields)
    print("RESULT: %s fails=%d dir=%s" % ("PASS" if rc == 0 else "FAIL", len(fails), out))
    return rc


if __name__ == "__main__":
    sys.exit(main())
