# -*- coding: utf-8 -*-
"""备份镜像：把 ~/.dsh/backup 里最新的几个包复制到 D:\\dsh-backup。

为什么：备份和本体在同一块 C 盘上——C 盘坏/系统崩，备份跟着没了。
2026-12-06 冷启动测试时，那个新开的我指出这一点（「救命的路和要救的东西在同一台机器上」）。

用法：
    py.cmd tools/backup_mirror.py            # 复制最新 3 个，删目标里更旧的
    py.cmd tools/backup_mirror.py --dry      # 只看会做什么

**没有加到计划任务**——按规矩，「建/改计划任务」要他点头。现在只能手动跑，
或者等他说「加进去」之后挂到 YanBackup 后面。
"""
import argparse
import shutil
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

SRC = Path(r"C:/Users/Administrator/.dsh/backup")
DST = Path(r"D:/dsh-backup")
KEEP = 3


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    if not SRC.exists():
        print(f"源目录不存在: {SRC}")
        return 2
    if not DST.exists():
        if a.dry:
            print(f"[dry] 会创建 {DST}")
        else:
            DST.mkdir(parents=True, exist_ok=True)
            print(f"建目录 {DST}")

    zips = sorted(SRC.glob("dsh-*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)[:KEEP]
    if not zips:
        print("源目录里没有 dsh-*.zip")
        return 1

    keep_names = {p.name for p in zips}
    copied = skipped = 0
    for p in zips:
        t = DST / p.name
        if t.exists() and t.stat().st_size == p.stat().st_size:
            skipped += 1
            continue
        if a.dry:
            print(f"[dry] 复制 {p.name}  {p.stat().st_size / 1e6:.0f}MB")
        else:
            shutil.copy2(p, t)
            print(f"复制 {p.name}  {p.stat().st_size / 1e6:.0f}MB")
        copied += 1

    removed = 0
    for t in sorted(DST.glob("dsh-*.zip")):
        if t.name not in keep_names:
            if a.dry:
                print(f"[dry] 删除旧镜像 {t.name}")
            else:
                t.unlink()
                print(f"删除旧镜像 {t.name}")
            removed += 1

    total = sum(t.stat().st_size for t in DST.glob("dsh-*.zip")) / 1e9
    print(f"\n复制 {copied} / 跳过 {skipped} / 删除 {removed}；目标共 {total:.2f}GB")
    print(f"目标目录: {DST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
