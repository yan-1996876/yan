#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""selfcheck.py — 查"我自己的文件"有没有硬伤。
只做能给出确定结论的检查，不猜。用法：py.cmd tools/selfcheck.py [--quiet]
退出码：0 全过 / 1 有 FAIL。
"""
import io
import json
import os
import py_compile
import re
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(os.path.expanduser("~")) / ".dsh"
PY = sys.executable
RESULT = []


def add(name, ok, detail=""):
    RESULT.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + ((" :: " + detail) if detail else ""))


def walk(base, pattern, skip=("__pycache__", "node_modules", ".venv", "backup", "tmp", "dsh-runtimes", "old")):
    for p in Path(base).rglob(pattern):
        if any(s in p.parts for s in skip):
            continue
        yield p


def check_py_compile():
    bad = []
    for f in walk(ROOT, "*.py"):
        try:
            py_compile.compile(str(f), doraise=True, cfile=str(Path(tempfile.gettempdir()) / "sc.pyc"))
        except Exception as e:
            bad.append("%s: %s" % (f.relative_to(ROOT), str(e).splitlines()[-1][:120]))
    add("python 语法可编译", not bad, "; ".join(bad[:3]))


def check_js_syntax():
    node = None
    for c in [ROOT / "dsh-runtimes" / "dsh-primary-runtime" / "dependencies" / "node" / "bin" / "node.exe",
              Path("C:/Program Files/nodejs/node.exe")]:
        if c.exists():
            node = c
            break
    if not node:
        add("node 语法检查", True, "跳过：找不到 node.exe")
        return
    files = list(walk(ROOT / "self", "*.js")) + list(walk(ROOT / "plugins", "*.js"))
    plug = Path(os.path.expanduser("~")) / ".dsh" / "profiles" / "desktop" / "node_modules" / "@local"
    files += list(walk(plug, "*.js"))
    bad = []
    for f in files:
        p = subprocess.run([str(node), "--check", str(f)], capture_output=True)
        if p.returncode != 0:
            bad.append("%s: %s" % (f.name, p.stderr.decode("utf-8", "replace").splitlines()[-1][:100]))
    add("js 语法可解析", not bad, "; ".join(bad[:3]))


def check_cmd_ascii():
    bad = []
    for f in list(walk(ROOT, "*.cmd")):
        raw = f.read_bytes()
        try:
            raw.decode("ascii")
        except UnicodeDecodeError:
            bad.append(f.name)
    add(".cmd 全为 ASCII（防 GBK 读崩）", not bad, ", ".join(bad))


def check_ps1_bom():
    bad = []
    for f in list(walk(ROOT, "*.ps1")):
        raw = f.read_bytes()
        nonascii = any(b > 127 for b in raw)
        if nonascii and not raw.startswith(b"\xef\xbb\xbf"):
            bad.append(f.name)
    add(".ps1 含中文则带 UTF-8 BOM", not bad, ", ".join(bad))


def check_json():
    bad = []
    js = [ROOT / "self" / "STATE.jsonl"]
    js += [p for p in [Path(os.path.expanduser("~")) / ".dsh" / "voice" / "heartbeat-state.json",
                       Path(os.path.expanduser("~")) / ".dsh" / "self" / "heartbeat-state.json",
                       Path(os.path.expanduser("~")) / ".dsh-qqbot" / "model-prefs.json",
                       Path(os.path.expanduser("~")) / ".dsh-qqbot" / "muted.json"] if p.exists()]
    for f in js:
        try:
            if f.suffix == ".jsonl":
                for i, line in enumerate(io.open(f, encoding="utf-8"), 1):
                    if line.strip():
                        json.loads(line)
            else:
                json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:
            bad.append("%s:%s" % (f.name, str(e)[:80]))
    add("json/jsonl 可解析", not bad, "; ".join(bad))


def check_agents_paths():
    f = ROOT / "AGENTS.md"
    text = f.read_text(encoding="utf-8")
    cands = set(re.findall(r"`(~?/?\.dsh/[^`\s]+|C:/Users/Administrator/\.dsh/[^`\s]+)`", text))
    missing = []
    for c in sorted(cands):
        p = Path(c.replace("~", str(Path(os.path.expanduser("~")))))
        if any(ch in str(p) for ch in ("*", "?", "YYYY", "HHMM")) or p.suffix == ".off":
            base = p.parent if not p.parent.exists() is False else p.parent
            continue
        if not p.exists():
            missing.append(c)
    add("AGENTS.md 里写的路径都存在", not missing, ", ".join(missing[:5]))


def check_db():
    db = ROOT / "memory" / "mem.db"
    try:
        con = sqlite3.connect(str(db))
        ok = con.execute("pragma integrity_check").fetchone()[0]
        n1 = con.execute("select count(*) from mem").fetchone()[0]
        n2 = con.execute("select count(*) from mem_fts").fetchone()[0]
        con.close()
        add("mem.db 完整且 FTS 同步", ok == "ok" and n1 == n2, "integrity=%s mem=%d fts=%d" % (ok, n1, n2))
    except Exception as e:
        add("mem.db 完整且 FTS 同步", False, str(e)[:120])


def run(cmd, timeout=60):
    p = subprocess.run(cmd, capture_output=True, timeout=timeout)
    return p.returncode, p.stdout.decode("utf-8", "replace") + p.stderr.decode("utf-8", "replace")


def check_boot_stable():
    try:
        rc1, a = run([PY, str(ROOT / "self" / "state.py"), "boot"])
        rc2, b = run([PY, str(ROOT / "self" / "state.py"), "boot"])
        add("state.py boot 两次逐字相同", rc1 == 0 and rc2 == 0 and a == b and len(a) > 50,
            "len=%d/%d" % (len(a), len(b)))
    except Exception as e:
        add("state.py boot 两次逐字相同", False, str(e)[:120])


def check_say_dry():
    try:
        rc, out = run([PY, str(ROOT / "tools" / "say.py"), "--dry", "检查"])
        add("say.py --dry 路线正常", rc == 0 and "route:" in out, out.strip().splitlines()[0][:80] if out.strip() else "")
    except Exception as e:
        add("say.py --dry 路线正常", False, str(e)[:120])


def check_ears_import():
    try:
        rc, out = run([PY, "-c", "import ast,sys;ast.parse(open(r'%s',encoding='utf-8').read());print('ok')" % (ROOT / "voice" / "ears.py")])
        add("ears.py 可解析", rc == 0 and "ok" in out, "")
    except Exception as e:
        add("ears.py 可解析", False, str(e)[:120])


def check_plugin_sync():
    src = Path("C:/Users/Administrator/Documents/deepseek-harness/default-workspace/plugins/dsh-self-boot/index.js")
    dst = Path(os.path.expanduser("~")) / ".dsh" / "profiles" / "desktop" / "node_modules" / "@local" / "dsh-self-boot" / "index.js"
    if not (src.exists() and dst.exists()):
        add("self-boot 源与运行副本一致", False, "缺文件")
        return
    import hashlib
    h = lambda p: hashlib.md5(p.read_bytes()).hexdigest()
    add("self-boot 源与运行副本一致", h(src) == h(dst), "%s vs %s" % (h(src)[:8], h(dst)[:8]))


def check_conf():
    p = ROOT / "voice" / "say.conf"
    try:
        kv = dict(l.split("=", 1) for l in p.read_text(encoding="utf-8").splitlines() if "=" in l)
        kv = {k.strip(): v.strip() for k, v in kv.items()}
        ok = kv.get("route") in ("local", "volc") and kv.get("voice") in ("jie", "vv", "he")
        add("say.conf 取值合法", ok, str(kv))
    except Exception as e:
        add("say.conf 取值合法", False, str(e)[:100])


def main():
    print("== selfcheck %s ==" % ROOT)
    for fn in (check_py_compile, check_js_syntax, check_cmd_ascii, check_ps1_bom, check_json,
               check_agents_paths, check_db, check_boot_stable, check_say_dry, check_ears_import,
               check_plugin_sync, check_conf):
        try:
            fn()
        except Exception as e:
            add(fn.__name__, False, "检查本身崩了: %s" % str(e)[:120])
    bad = [r for r in RESULT if not r[1]]
    print("-- %d 项，%d 个 FAIL --" % (len(RESULT), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
