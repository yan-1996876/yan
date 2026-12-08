"""每周 synthesis：把最近 N 天的 log 页折叠成一页「学到什么」。

用法：
  py.cmd tools/synth.py [--days 7] [--out 路径]

只做机械部分：汇总事实条数、抽取「决定」「摩擦」；
「学到什么」「哪条以后能用」留空给人/自己填——那是判断，不该自动生成。
"""
import re
import sys
from datetime import date, timedelta
from pathlib import Path

SELF = Path(r"C:/Users/Administrator/.dsh/self")
LOGDIR = SELF / "log"

SECTION = re.compile(r"^##\s+(事实|决定|摩擦|下一步)")


def split_sections(text: str):
    out, cur = {}, None
    for ln in text.splitlines():
        m = SECTION.match(ln)
        if m:
            cur = m.group(1)
            out[cur] = []
            continue
        if ln.startswith("## "):
            cur = None
            continue
        if cur:
            out[cur].append(ln)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def main() -> int:
    args = sys.argv[1:]
    days = 7
    out_path = None
    if "--days" in args:
        days = int(args[args.index("--days") + 1])
    if "--out" in args:
        out_path = Path(args[args.index("--out") + 1])

    today = date.today()
    start = today - timedelta(days=days - 1)
    pages = []
    for i in range(days):
        d = start + timedelta(days=i)
        p = LOGDIR / f"{d.isoformat()}.md"
        if p.exists():
            pages.append((d.isoformat(), split_sections(p.read_text(encoding="utf-8"))))

    if not pages:
        print("no log pages in range")
        return 2

    lines = [
        f"# Synthesis {start.isoformat()} → {today.isoformat()}（{len(pages)} 页）",
        "",
        "> 机械汇总。判断留空，等周日结账时填。",
        "",
        "## 这几天做了什么",
        "",
    ]
    for day, sec in pages:
        facts = [l for l in sec.get("事实", "").splitlines() if l.strip().startswith("-")]
        lines.append(f"- **{day}** {len(facts)} 条")
    lines += ["", "## 决定（带备选）", ""]
    any_dec = False
    for day, sec in pages:
        body = sec.get("决定", "").strip()
        body = "\n".join(l for l in body.splitlines() if l.strip().startswith("-"))
        if body:
            any_dec = True
            lines.append(f"### {day}")
            lines.append(body)
            lines.append("")
    if not any_dec:
        lines += ["- （无）", ""]

    lines += ["## 摩擦", ""]
    any_fric = False
    for day, sec in pages:
        body = "\n".join(
            l for l in sec.get("摩擦", "").splitlines() if l.strip().startswith("-")
        )
        if body:
            any_fric = True
            lines.append(f"### {day}")
            lines.append(body)
            lines.append("")
    if not any_fric:
        lines += ["- （无）", ""]

    lines += [
        "## 学到什么（待填）",
        "",
        "- 哪条以后能用：",
        "- 哪条已经没用：",
        "- 有没有一类错重复出现：",
        "",
    ]
    text = "\n".join(lines)
    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"wrote {out_path}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
