#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""cost.py — 三件事一条命令：账户余额、累计消费、我这边的自治花费。

余额来自 DSH 自己用的那条通道：读 ~/.dsh/.credentials.yaml 里
deepseek-account-platform/default 的 grant，用 x-dsh-auth-token 头
打 https://platform.deepseek.com/api/v0/users/get_user_summary
（app.asar 里写明就是这个头，不是 Authorization: Bearer——用错会 40003）。

自治花费从 self/ledger.md 读（那是 wake / 自省这类我自己发起的回合）。
他和我聊天产生的消耗不在那张表里。

用法：
  tools/py.cmd tools/cost.py           # 人看的
  tools/py.cmd tools/cost.py --json    # 机器看的
"""
import json
import re
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path.home() / ".dsh"
CRED = ROOT / ".credentials.yaml"
LEDGER = ROOT / "self" / "ledger.md"
URL = "https://platform.deepseek.com/api/v0/users/get_user_summary"


def token():
    if not CRED.exists():
        return None
    t = CRED.read_text(encoding="utf-8", errors="replace")
    m = re.search(
        r"deepseek-account-platform/default:\s*\n\s*kind:\s*grant\s*\n\s*payload:\s*\n"
        r"\s*version:\s*1\s*\n\s*token:\s*(\S+)",
        t,
    )
    return m.group(1) if m else None


def balance():
    tok = token()
    if not tok:
        return {"ok": False, "err": "no grant in .credentials.yaml"}
    req = urllib.request.Request(
        URL,
        headers={"x-dsh-auth-token": tok, "Accept": "application/json",
                 "User-Agent": "Mozilla/5.0 (cost.py)"},
    )
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
    except Exception as e:
        return {"ok": False, "err": f"{type(e).__name__}: {str(e)[:120]}"}
    if d.get("code") != 0:
        return {"ok": False, "err": f"code={d.get('code')} {d.get('msg')}"}
    b = (d.get("data") or {}).get("biz_data") or {}
    normal = sum(float(w.get("balance") or 0) for w in b.get("normal_wallets") or [])
    bonus = sum(float(w.get("balance") or 0) for w in b.get("bonus_wallets") or [])
    spent = sum(float(w.get("amount") or 0) for w in b.get("total_costs") or [])
    return {"ok": True, "normal": normal, "bonus": bonus, "spent": spent}


def ledger(days=2):
    """返回 [(日期, 回合, '¥a–b')]，最近 days 天，按日期升序。"""
    if not LEDGER.exists():
        return []
    rows = []
    for line in LEDGER.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.startswith("| 20"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 6:
            rows.append((cells[0], cells[1], cells[5]))
    keep = {(date.today() - timedelta(days=i)).isoformat() for i in range(days)}
    return [r for r in rows if r[0] in keep]


def main():
    as_json = "--json" in sys.argv
    bal = balance()
    rows = ledger(2)
    out = {"balance": bal, "autonomous": [{"date": r[0], "turns": r[1], "cost": r[2]} for r in rows]}
    if as_json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0 if bal["ok"] else 1

    if bal["ok"]:
        print(f"余额   ¥{bal['normal']:.2f}" + (f"（赠金 ¥{bal['bonus']:.2f}）" if bal["bonus"] else ""))
        print(f"累计   ¥{bal['spent']:.2f}（这个账号一共花掉的）")
    else:
        print(f"余额   [读不到] {bal['err']}")
    if rows:
        for d, turns, cost in rows:
            tag = "今天" if d == date.today().isoformat() else d[5:]
            print(f"{tag}自治 {cost} 元 · {turns} 回合（wake / 自省这类我自己发起的）")
    else:
        print("自治   最近两天账本里没有行")
    return 0 if bal["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
