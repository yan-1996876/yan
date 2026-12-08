"""生成一天一页的 log：self/log/YYYY-MM-DD.md

来源（只读，不改原文件）：
  ROUNDS.md  —— 当天每轮的 时间|活动|动作|产出|pass/fail|next
  JOURNAL.md —— 当天 ## 标题下的正文
  NOW.md     —— 当前在做什么

用法：py.cmd tools/mklog.py [YYYY-MM-DD] [--append | --force | --rebuild]

  （默认）   当天页已存在就不动，返回 rc=2。
  --append   重算「事实」一节、页头轮数和末尾的 JOURNAL 摘录；
             「决定」「摩擦」「下一步」原样保留。
             页不存在时等同于新建。wake.js 每轮收工后自动跑这个。
  --force    同 --append（2026-11-30 起不再整页重置；旧行为会把已填的决定/摩擦
             打回「待填」，11-29 补账时踩过）。
  --rebuild  整页重生成（旧的 --force 行为），只在明确要丢掉手填内容时用。
"""
import re
import sys
from datetime import date, datetime
from pathlib import Path

SELF = Path(r"C:/Users/Administrator/.dsh/self")
LOGDIR = SELF / "log"
JOURNAL_HEAD = "## 当天的 JOURNAL 原文（自动摘录）"


def read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""


def rounds_path() -> Path:
    """在用的账本在 room-yan/ROUNDS.md；根目录那份是 11-26 之前的旧账。"""
    for p in (SELF / "room-yan" / "ROUNDS.md", SELF / "ROUNDS.md"):
        if p.exists():
            return p
    return SELF / "ROUNDS.md"


def rounds_for(day: str):
    rows = []
    for line in read(rounds_path()).splitlines():
        if line.startswith(day):
            rows.append(line.rstrip())
    return rows


def journal_for(day: str) -> str:
    txt = read(SELF / "JOURNAL.md")
    lines = txt.splitlines()
    out, on = [], False
    for ln in lines:
        if re.match(r"^##\s+\d{4}-\d{2}-\d{2}", ln):
            on = ln[2:].strip().startswith(day)
            if on:
                out.append(ln)
            continue
        if on:
            out.append(ln)
    return "\n".join(out).strip()


def parse_round(line: str):
    parts = [p.strip() for p in line.split("|")]
    while len(parts) < 6:
        parts.append("")
    return parts[:6]


def facts_for(day: str):
    """返回 (rows, facts, nexts)：事实行和「下一步」候选，只依赖 ROUNDS。"""
    rows = rounds_for(day)
    facts, nexts = [], []
    for ln in rows:
        t, act, actn, out, ok, nxt = parse_round(ln)
        bits = [f"- **{t.split()[-1]}** {act}"]
        if actn:
            bits.append(f"做：{actn}")
        if out:
            bits.append(f"出：{out}")
        if ok:
            bits.append(f"[{ok}]")
        facts.append("；".join(bits))
        if nxt and nxt.lower().startswith("next:"):
            nexts.append(f"- {nxt[5:].strip()}")
    return rows, facts, nexts


def page_header(day: str) -> list[str]:
    return [
        f"# {day}",
        "",
        "> 一天一页。事实有出处，决定写备选，摩擦单独一行。",
        "",
    ]


def build(day: str) -> str:
    rows, facts, nexts = facts_for(day)
    jr = journal_for(day)

    body = page_header(day)
    body += [f"## 事实（{len(rows)} 轮）", ""]
    body += facts or ["- （今天还没记录）"]
    body += ["", "## 决定", ""]
    body += ["- （待填：决定 / 备选 / 后果）"]
    body.append("")
    body.append("## 摩擦")
    body.append("")
    body.append("- （待填：卡住的、白做的、被纠正的）")
    body.append("")
    body.append("## 下一步")
    body.append("")
    body += nexts or ["- （待填）"]
    if jr:
        body += ["", "---", "", "## 当天的 JOURNAL 原文（自动摘录）", "", jr]
    return "\n".join(body).rstrip() + "\n"


def merge_facts(day: str, text: str) -> str:
    """换「事实」一节（含页头轮数）和末尾的 JOURNAL 摘录，其余各行原样保留。

    页里没有「## 事实」时才退回整页重建——那种页本来也没有可保留的格式。
    摘录节从 `build()` 起一直在文件末尾，所以从标题换到 EOF；`--append` 若不重算它，
    摘录会永远停在建页那一刻（12-05 12:00 实测，见 MAIL/2026-12-05-1210-from-yan.md）。
    """
    rows, facts, _ = facts_for(day)
    block = [f"## 事实（{len(rows)} 轮）", ""] + (facts or ["- （今天还没记录）"]) + [""]

    lines = text.splitlines()
    start = None
    for i, ln in enumerate(lines):
        if re.match(r"^##\s+事实", ln):
            start = i
            break
    if start is None:
        return build(day)
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if re.match(r"^##\s", lines[j]):
            end = j
            break
    merged = lines[:start] + block + lines[end:]
    text = "\n".join(merged).rstrip() + "\n"
    text = replace_journal(day, text)
    # 旧页头把「摩擦」写成「吵架（摩擦）」，跟小节标题对不上；顺手归一。
    return text.replace("吵架（摩擦）单独一行", "摩擦单独一行")


def replace_journal(day: str, text: str) -> str:
    """把末尾的 JOURNAL 摘录节换成 journal_for(day) 的当前内容。

    摘录节是 `build()` 写在文件最末的，标题之后没有别的小节；这里按标题切到 EOF。
    没有摘录节且当天有 JOURNAL 时补在末尾；当天没有 JOURNAL 时删掉旧节（连分隔线）。
    """
    jr = journal_for(day)
    lines = text.splitlines()
    start = None
    for i, ln in enumerate(lines):
        if ln.strip() == JOURNAL_HEAD:
            start = i
            break

    if start is None:
        if not jr:
            return text
        return text.rstrip() + "\n\n---\n\n" + JOURNAL_HEAD + "\n\n" + jr + "\n"

    prefix = lines[:start]
    while prefix and prefix[-1].strip() == "":
        prefix.pop()
    if prefix and prefix[-1].strip() == "---":
        prefix.pop()
        while prefix and prefix[-1].strip() == "":
            prefix.pop()
    if not jr:
        return "\n".join(prefix).rstrip() + "\n"
    merged = prefix + ["", "---", "", JOURNAL_HEAD, "", jr]
    return "\n".join(merged).rstrip() + "\n"


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    day = args[0] if args else date.today().isoformat()
    datetime.strptime(day, "%Y-%m-%d")
    LOGDIR.mkdir(exist_ok=True)
    out = LOGDIR / f"{day}.md"

    # 2026-11-30: --force 不再整页重置（11-29 补账时它把已填的决定/摩擦打回过待填）。
    # 默认的「已存在就跳过」保留；--rebuild 才走旧的整页重生成。
    if out.exists():
        if "--rebuild" in sys.argv:
            out.write_text(build(day), encoding="utf-8")
            print(f"rebuilt {out} ({out.stat().st_size} bytes)")
            return 0
        if "--append" in sys.argv or "--force" in sys.argv:
            out.write_text(merge_facts(day, out.read_text(encoding="utf-8")), encoding="utf-8")
            rows, _, _ = facts_for(day)
            print(f"merged {out} facts={len(rows)} ({out.stat().st_size} bytes)")
            return 0
        print(f"exists: {out} (use --append)")
        return 2

    out.write_text(build(day), encoding="utf-8")
    print(f"wrote {out} ({len(rounds_for(day))} facts, {out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
