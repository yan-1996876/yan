#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""wakecheck.py —— wake 判据 v2 的只读复核器。

为什么有它（2026-12-04 晏来信）：判据 v2 每天要跑 8 次，原先每次手写一段 py。
12-03 用 PowerShell `Select-String`/`Count` 报 2（真值 3），12-04 正则漏了行首
`- `，把①读成 page=0。两次都不是 wake 漏记，是量具假红。手写检查器本身就是错误源。

用法：
    py.cmd tools/wakecheck.py [--date YYYY-MM-DD] [--root PATH]

    --date  默认今天。
    --root  默认 ~/.dsh/self（指向 self 目录，不是 ~/.dsh）。

检查：
    ① 当天 `log/<date>.md` 的 `**HH:MM**` 集合 vs `room-yan/ROUNDS.md`（回退
      根目录 ROUNDS.md）当天行首时刻集合，双向空 = PASS。
    ② 当天非补记 ROUNDS 行数 vs `HEARTBEAT.log` 当天 distinct `wake#N ok` 的个数。
       补记只认第 2 字段开头 `[补记@`；0 = 0 标 STRUCTURAL，不算红。
    ③ 根目录同名副本（NOW/ROUNDS/PARKED.md）是否比 `room-yan/` 在用那份更新。
       更新 = 有人把这一轮写到了停用的根副本上（11-17、12-04 两次读到
       `self/NOW.md` 的同源毛病）。根副本更旧或同秒都算 PASS。
退出码：0 全过 / 1 有 FAIL / 2 输入缺失（页或 ROUNDS 不存在，或日期不合法）。

只读：不写 ROUNDS、页、HEARTBEAT，不调 mklog。全部按 utf-8-sig 读。
"""
import argparse
import re
import sys
from datetime import date, datetime
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

DEFAULT_ROOT = Path.home() / ".dsh" / "self"

TIME_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})\s*\|")
PAGE_TIME_RE = re.compile(r"^\s*(?:-\s+)?\*\*(\d{2}:\d{2})\*\*")
WAKE_RE = re.compile(r"^\[(\d{4}-\d{2}-\d{2})[^\]]*\]\s+wake#(\d+)\s+ok\b")


def read_text(p: Path) -> str:
    """utf-8-sig：12-03 的假数就是编码/读法造成的，这里不再让 BOM 混进第一行。"""
    return p.read_text(encoding="utf-8-sig")


def find_rounds(root: Path):
    for p in (root / "room-yan" / "ROUNDS.md", root / "ROUNDS.md"):
        if p.exists():
            return p
    return None


def parse_rounds(path: Path, day: str):
    """返回 (rows, non_makeup, times, makeup_times)。"""
    rows = 0
    non_makeup = 0
    times = []
    makeup_times = []
    for line in read_text(path).splitlines():
        m = TIME_RE.match(line)
        if not m or m.group(1) != day:
            continue
        rows += 1
        hhmm = m.group(2)
        times.append(hhmm)
        fields = line.split("|")
        second = fields[1].strip() if len(fields) > 1 else ""
        if second.startswith("[补记@"):
            makeup_times.append(hhmm)
        else:
            non_makeup += 1
    return rows, non_makeup, times, makeup_times


def parse_page(path: Path):
    times = []
    for line in read_text(path).splitlines():
        m = PAGE_TIME_RE.match(line)
        if m:
            times.append(m.group(1))
    return times


def parse_wakes(path: Path, day: str):
    """当天 distinct wake#N ok 的 N（升序）。文件缺失返回 None。"""
    if not path.exists():
        return None
    ids = set()
    for line in read_text(path).splitlines():
        m = WAKE_RE.match(line)
        if m and m.group(1) == day:
            ids.add(int(m.group(2)))
    return sorted(ids)


def fmt(values):
    return ",".join(values) if values else "(none)"


STALE_NAMES = ("NOW.md", "ROUNDS.md", "PARKED.md")


def stale_copies(root: Path):
    """根副本比 room-yan/ 在用那份新 → 有人把这一轮写错了地方。

    返回 [(名字, 根 mtime, 在用 mtime)]；在用那份缺失时第三项为 None。
    """
    bad = []
    for name in STALE_NAMES:
        canon = root / "room-yan" / name
        dup = root / name
        if not dup.exists():
            continue
        if not canon.exists():
            bad.append((name, dup.stat().st_mtime, None))
        elif dup.stat().st_mtime > canon.stat().st_mtime:
            bad.append((name, dup.stat().st_mtime, canon.stat().st_mtime))
    return bad


def fmt_mtime(t: float) -> str:
    return datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M")


def main() -> int:
    ap = argparse.ArgumentParser(description="wake 判据 v2 只读复核")
    ap.add_argument("--date", default=date.today().isoformat(), help="YYYY-MM-DD，默认今天")
    ap.add_argument("--root", default=str(DEFAULT_ROOT), help="self 目录，默认 ~/.dsh/self")
    args = ap.parse_args()

    day = args.date
    try:
        date.fromisoformat(day)
    except ValueError:
        print(f"日期不合法：{day!r}（要 YYYY-MM-DD）")
        return 2

    root = Path(args.root).expanduser()
    rounds_path = find_rounds(root)
    page_path = root / "log" / f"{day}.md"

    missing = []
    if rounds_path is None:
        missing.append(f"ROUNDS（找过 {root / 'room-yan' / 'ROUNDS.md'} 与 {root / 'ROUNDS.md'}）")
    if not page_path.exists():
        missing.append(f"页 {page_path}")
    if missing:
        print("缺输入：" + "；".join(missing))
        print("RESULT: rc=2")
        return 2

    rows, non_makeup, r_times, makeup_times = parse_rounds(rounds_path, day)
    page_times = parse_page(page_path)
    wake_ids = parse_wakes(root / "HEARTBEAT.log", day)

    print(f"date: {day}")
    print(f"rounds: {rounds_path}")
    print(f"page:   {page_path}")
    print()
    print(f"ROUNDS rows={rows} non_makeup={non_makeup}")
    print(f"ROUNDS times={fmt(r_times)}")
    if makeup_times:
        print(f"ROUNDS makeup times={fmt(makeup_times)}")
    print(f"page times={fmt(page_times)}")
    print()

    r_set, p_set = set(r_times), set(page_times)
    page_only = sorted(p_set - r_set)
    rounds_only = sorted(r_set - p_set)
    check1 = not page_only and not rounds_only
    print(f"① page_only={fmt(page_only)}  rounds_only={fmt(rounds_only)}  "
          f"{'PASS' if check1 else 'FAIL'}")

    if wake_ids is None:
        check2 = False
        print(f"② non_makeup={non_makeup}  wake_ids=(none)  wake_log=MISSING")
        print("② FAIL（HEARTBEAT.log 不存在，无法核对）")
    else:
        wake_str = ",".join(str(n) for n in wake_ids) if wake_ids else "(none)"
        head = f"② non_makeup={non_makeup}  wake_ids={wake_str} ({len(wake_ids)})"
        if non_makeup == 0 and not wake_ids:
            check2 = True
            print(f"{head}  STRUCTURAL（当天首轮，尚无 wake）")
        elif non_makeup == len(wake_ids):
            check2 = True
            print(f"{head}  PASS")
        else:
            check2 = False
            print(f"{head}  FAIL")

    stale = stale_copies(root)
    check3 = not stale
    if not stale:
        print(f"③ checked={fmt(list(STALE_NAMES))} newer=(none)  PASS")
    for name, dup_m, canon_m in stale:
        if canon_m is None:
            print(f"③ {name}: 根副本 {fmt_mtime(dup_m)}，room-yan 那份缺失 → FAIL")
        else:
            print(f"③ {name}: 根副本 {fmt_mtime(dup_m)} 新于 room-yan {fmt_mtime(canon_m)} → FAIL（写到停用副本了）")

    ok = check1 and check2 and check3
    print()
    print(f"RESULT: {'PASS' if ok else 'FAIL'} rc={0 if ok else 1}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
