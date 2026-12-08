"""定期备份：把「重启也丢不掉的东西」打成 zip，保留最近 N 份。

改打包范围 / KEEP / prune 之前：先看 ~/.dsh/self/DEAD-ENDS.md 与 DECISIONS.md，
再跑 py.cmd self/health.py --dry --verbose 看备份那条现在是 ok 还是 warn。

只备份有意义的：
- .dsh/AGENTS.md、self（去掉可重建的 market 索引）、sessions（对话库）
- .dsh/voice 的脚本与说明（音频样本不备）、.dsh/tools
- profiles/desktop 的配置与 @local 三个插件（不含 node_modules 其余部分）
- .dsh/memory（mem.db 与全部脚本；不带 mem.db.bak-*，那是滚动快照，主库才是真相）
- .dsh-qqbot（去掉 media）、.hindsight/coding-agent.json、.agents/skills

不含密钥：.credentials.yaml、secrets/* 一律不进包（2026-11-05 改，凭据单独保管）。

用法：
    python backup.py            # 备份一次
    python backup.py --dry-run  # 只统计不打包
"""
import os
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(r"C:\Users\Administrator")
OUT_DIR = ROOT / ".dsh" / "backup"
KEEP = 7  # 一周七份；memory 入包后每份实测约 103MB，7 份约 720MB

# (源目录, 备份里的相对路径, 忽略规则)
TREES = [
    (ROOT / ".dsh" / "self", "dsh/self", ["market", "variants/compare.jpg"]),
    (ROOT / ".dsh" / "sessions", "dsh/sessions", []),
    (ROOT / ".dsh" / "voice", "dsh/voice", ["*.wav", "*.mp3", "candidates", "_last*"]),
    (ROOT / ".dsh" / "tools", "dsh/tools", ["__pycache__", "adb", "node_modules"]),
    (ROOT / ".dsh" / "memory", "dsh/memory", ["__pycache__", "mem.db.bak-*", "*.bak-*", "*.tmp", "*.png"]),
    (ROOT / ".dsh" / "profiles" / "desktop" / "node_modules" / "@local", "dsh/profiles/desktop/node_modules/@local", []),
    (ROOT / ".dsh" / "rescue" / "out", "dsh/rescue", []),
    (ROOT / ".dsh-qqbot", "dsh-qqbot", ["media"]),
    (ROOT / ".agents" / "skills", "agents/skills", []),
]

FILES = [
    (ROOT / ".dsh" / "AGENTS.md", "dsh/AGENTS.md"),
    (ROOT / ".dsh" / "profiles" / "desktop" / "cordis.patch.yml", "dsh/profiles/desktop/cordis.patch.yml"),
    (ROOT / ".dsh" / "profiles" / "desktop" / "package.json", "dsh/profiles/desktop/package.json"),
    (ROOT / ".hindsight" / "coding-agent.json", "hindsight/coding-agent.json"),
]


def skip(name: str, patterns) -> bool:
    from fnmatch import fnmatch
    return any(fnmatch(name, p) for p in patterns)


def log(line: str) -> None:
    """成功和失败都写一行——只写成功时，失败那晚看起来像「没跑」。"""
    try:
        with open(OUT_DIR / "backup.log", "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError as e:
        print(f"log failed: {e}")


def quarantine(out: Path, why: str) -> None:
    """失败留下的包改名，别占 KEEP 名额。

    留着它不会被删，但下一晚正常包进来时，被 olds[:-KEEP] 挤掉的是旧的好包，
    等于把「今晚删错」推迟成「明晚删错一个」。改名后 glob("dsh-*.zip") 自然不数它。
    """
    try:
        doomed = out.with_suffix(".zip.incomplete")
        out.replace(doomed)
        print(f"quarantined: {doomed.name}")
    except OSError as e:
        print(f"rename failed: {e}")
    log(f"FAIL {why} pkg={out.name}")


SECRET_HINTS_HARD = ("secret", "credential", ".key", ".pem")
SECRET_HINTS_SOFT = ("token", "password", "passwd", "apikey", "api_key")


def secret_leaks(names) -> list:
    """包里不该出现的东西：文件名本身就带密钥仓特征，直接拦。

    上次 `.credentials.yaml` 就是这么漏进去的——排除靠的是 TREES 没走到它，
    不是「机器知道它不该在」。这条把那句没说出口的假设变成可执行的检查。
    """
    return sorted(n for n in names if any(h in n.lower() for h in SECRET_HINTS_HARD))


def secret_soft(names) -> list:
    """文件名里带 token/password 这类词：记警告，但照打包。

    2026-11-26 改。`token` 是技术笔记里最正常的词；11-23 一篇
    `2026-11-23-1912-csrf-token在cookie-卡人的是业务id.md` 让 11-24、11-25
    两晚备份被 quarantine 成 .incomplete。名字从来不是密钥的判据——
    真 token 放在 notes/a.md 里，这个检查一样看不见。假阴性没变，
    假阳性却要写作去迁就，所以降成软警告。
    """
    return sorted(n for n in names if any(h in n.lower() for h in SECRET_HINTS_SOFT))


def main() -> int:
    dry = "--dry-run" in sys.argv
    stamp = time.strftime("%Y%m%d-%H%M%S")
    out = OUT_DIR / f"dsh-{stamp}.zip"
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    total_files = 0
    stage = Path(tempfile.mkdtemp(prefix="dshbak-"))
    try:
        for src, rel, ignores in TREES:
            if not src.exists():
                print(f"skip missing: {src}")
                continue
            dst = stage / rel
            shutil.copytree(
                src,
                dst,
                ignore=lambda d, names: [n for n in names if skip(n, ignores)],
                dirs_exist_ok=True,
            )
        for src, rel in FILES:
            if not src.exists():
                print(f"skip missing: {src}")
                continue
            dst = stage / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

        for p in stage.rglob("*"):
            if p.is_file():
                total_files += 1
        if dry:
            sizes = sum(p.stat().st_size for p in stage.rglob("*") if p.is_file())
            print(f"dry-run: {total_files} files, {sizes/1024/1024:.1f} MB -> would write {out.name}")
            return 0

        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for p in sorted(stage.rglob("*")):
                if p.is_file():
                    zf.write(p, p.relative_to(stage).as_posix())
    finally:
        shutil.rmtree(stage, ignore_errors=True)

    size = out.stat().st_size
    # 自检：能打开、目录完整（损坏的备份比没有更糟）
    with zipfile.ZipFile(out) as zf:
        bad = zf.testzip()
        names = set(zf.namelist())
    if bad:
        print(f"BAD ENTRY: {bad}")
        quarantine(out, f"bad-entry={bad}")
        return 2
    # 壳好之外还要「没多出不该有的」：密钥进包比缺文件更糟，缺了是丢，多了是漏。
    leaked = secret_leaks(names)
    if leaked:
        print("SECRET in new backup: " + ", ".join(leaked[:5]))
        quarantine(out, "secret=" + ",".join(leaked[:3]))
        return 4
    soft = secret_soft(names)
    if soft:
        print("WARN soft-secret-name: " + ", ".join(soft[:5]))
    # 壳好 ≠ 内容在（make_kit 那次 .db 过滤 bug 就是先例）。
    # 删旧包之前必须确认关键文件真在包里，缺了就不删——宁可留一堆旧包，也不删掉最后一份好的。
    must = ["dsh/memory/mem.db", "dsh/AGENTS.md", "dsh/self/STATE.jsonl"]
    missing = [m for m in must if m not in names]
    if missing:
        print("MISSING in new backup: " + ", ".join(missing))
        print(f"NOT pruning (new package is incomplete): {out.name}")
        quarantine(out, "missing=" + ",".join(missing))
        return 3
    # 清理旧备份，只留最近 KEEP 份
    olds = sorted(OUT_DIR.glob("dsh-*.zip"))
    for old in olds[:-KEEP]:
        old.unlink(missing_ok=True)
        print(f"prune: {old.name}")

    msg = f"{time.strftime('%Y-%m-%d %H:%M:%S')} ok {out.name} files={total_files} entries={len(names)} size={size/1024/1024:.1f}MB keep={min(len(olds), KEEP)}"
    print(msg)
    log(msg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
