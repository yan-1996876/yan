#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""养工位：一个工位只干一件事——批量读文件，按固定四栏出结论。

用法：
    worker.py --role digest --in <文件或目录> --out <md>          # 真跑（会花豆包的 token）
    worker.py --role digest --in <文件或目录> --dry-run           # 只拼提示词，不调用、不花钱

输出固定四栏：结论 / 依据 / 不确定处 / 建议下一步。
每次调用都记台账 self/worker-ledger.md（时间、输入字数、耗时、模型、是否被采用=待我填）。

红线（NEXT 2026-11-06 13:19 定的，不许改）：
- 不碰决策、不写文件（除 --out 指定的这一个）。
- 不做多模型互相对话。
- key 不进脚本，只由 ask-doubao.mjs 从 secrets/ 读。
- 不改记忆库、不改 STATE。
"""
import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(r"C:\Users\Administrator\.dsh")
NODE = ROOT / "dsh-runtimes" / "dsh-primary-runtime" / "dependencies" / "node" / "bin" / "node.exe"
ASK = ROOT / "tools" / "ask-doubao.mjs"
LEDGER = ROOT / "self" / "worker-ledger.md"

ROLES = {
    "digest": (
        "你是一个只做归纳的工位。读下面的材料，只按四栏输出，不要寒暄、不要写代码、不要给建议之外的内容。\n"
        "四栏标题必须逐字是：结论 / 依据 / 不确定处 / 建议下一步\n"
        "- 结论：3 行以内，每条一句判断。\n"
        "- 依据：每条判断后面用括号注明材料里的原话片段或文件名。\n"
        "- 不确定处：材料没写清、或你推断的，明确列出来；没有就写「无」。\n"
        "- 建议下一步：最多 3 条，只写可执行动作。\n"
        "材料里如果没有答案，直接写「材料里没有」。"
    ),
}

MAX_CHARS = 24000


def gather(paths):
    """把文件或目录收成 ([(名字, 正文)], 总字数)。"""
    items = []
    for p in paths:
        q = Path(p)
        if q.is_dir():
            for f in sorted(q.rglob("*")):
                if f.is_file() and f.suffix.lower() in {".md", ".txt", ".json", ".jsonl", ".py", ".log"}:
                    items.append(f)
        elif q.is_file():
            items.append(q)
        else:
            raise SystemExit(f"找不到 {p}")
    out, total = [], 0
    for f in items:
        try:
            t = f.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        head = f"\n\n===== {f} =====\n"
        if total + len(t) > MAX_CHARS:
            t = t[: max(0, MAX_CHARS - total)]
        out.append(head + t)
        total += len(t)
        if total >= MAX_CHARS:
            break
    return "".join(out), total


def build_prompt(role, body):
    return f"{ROLES[role]}\n\n以下是材料（共 {len(body)} 字）：{body}"


def log(row):
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    if not LEDGER.exists():
        LEDGER.write_text("# 工位台账\n\n| 时间 | 角色 | 输入字数 | 耗时 | 模型 | 采用 | 备注 |\n|---|---|---|---|---|---|---|\n",
                          encoding="utf-8")
    line = "| {ts} | {role} | {chars} | {sec}s | {model} | 待填 | {note} |\n".format(**row)
    with LEDGER.open("a", encoding="utf-8") as fh:
        fh.write(line)


def main():
    ap = argparse.ArgumentParser(description="养工位：批量读文件 → 固定四栏结论")
    ap.add_argument("--role", default="digest", choices=sorted(ROLES))
    ap.add_argument("--in", dest="inputs", nargs="+", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("--model", default="pro")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    body, chars = gather(a.inputs)
    prompt = build_prompt(a.role, body)

    if a.dry_run:
        print(f"[dry-run] role={a.role} 材料 {chars} 字 提示词 {len(prompt)} 字 模型 {a.model}")
        print("-" * 60)
        print(prompt[:1200] + ("\n…（截断）" if len(prompt) > 1200 else ""))
        return 0

    out = a.out or str(ROOT / "self" / "worker-out" / f"{a.role}-{datetime.now():%Y%m%d-%H%M%S}.md")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    r = subprocess.run(
        [str(NODE), str(ASK), "--model", a.model, "--max", "1500", "--out", out, prompt],
        capture_output=True, encoding="utf-8", errors="replace", timeout=600,
    )
    sec = round(time.time() - t0, 1)
    text = Path(out).read_text(encoding="utf-8", errors="replace") if Path(out).exists() else ""
    # ask-doubao.mjs 出错时也返回 0 并把 ERROR 写进文件，必须自己认。
    bad = r.returncode != 0 or not text or "ERROR " in text or "AccountOverdue" in text or "Arrearage" in text
    ok = not bad and len(text.strip()) > 40
    if not ok:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        reason = next((ln for ln in lines if "ERROR" in ln.upper()), lines[0] if lines else "")
        reason = reason or (r.stderr or "").strip()[:120]
        try:
            Path(out).rename(Path(str(out) + ".failed"))
        except Exception:
            pass
        log({
            "ts": f"{datetime.now():%Y-%m-%d %H:%M:%S}",
            "role": a.role,
            "chars": chars,
            "sec": sec,
            "model": a.model,
            "note": f"失败 {reason[:80]}",
        })
        print(f"[失败的调用] rc={r.returncode} {reason[:200]}")
        return 2

    log({
        "ts": f"{datetime.now():%Y-%m-%d %H:%M:%S}",
        "role": a.role,
        "chars": chars,
        "sec": sec,
        "model": a.model,
        "note": f"→ {Path(out).name}",
    })
    print(f"ok {Path(out).name} · {chars} 字 · {sec}s")
    print(text[:800])
    return 0


if __name__ == "__main__":
    sys.exit(main())
