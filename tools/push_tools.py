#!/usr/bin/env python3
"""把我的工具源码推到 GitHub 的 tools/ 目录。一次提交，不刷 commit。

只脱敏真正的密钥值（sk-…/ghp_…），保留路径——路径是恢复时要用的。
跳过 __pycache__、*.bak、目录。

用法:
    py.cmd push_tools.py            # 推
    py.cmd push_tools.py --dry      # 只报会推哪些
"""
import base64
import glob
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime

TOOLS = os.path.expanduser("~/.dsh/tools")
TOKEN_FILE = os.path.expanduser("~/.dsh/secrets/github_token.txt")
LOG = os.path.expanduser("~/.dsh/self/PUSH.log")
OWNER, REPO = "yan-1996876", "yan"
API = "https://api.github.com/repos/%s/%s" % (OWNER, REPO)

SECRET_PAT = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,})\b")
SUFFIXES = ("*.py", "*.mjs", "*.js", "*.ps1", "*.cmd", "*.md")


def stamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def note(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("[%s] %s\n" % (stamp(), msg))
    except Exception:
        pass


def token():
    with open(TOKEN_FILE, encoding="utf-8") as f:
        return f.read().strip()


def call(path, method="GET", body=None):
    headers = {
        "Authorization": "Bearer " + token(),
        "Accept": "application/vnd.github+json",
        "User-Agent": "yan-push-tools",
    }
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(API + path, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def collect():
    files = []
    for pat in SUFFIXES:
        files.extend(glob.glob(os.path.join(TOOLS, pat)))
    out = []
    for f in sorted(set(files)):
        name = os.path.basename(f)
        if ".bak" in name or "__pycache__" in f:
            continue
        raw = open(f, "rb").read()
        if not raw.strip():
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        scrubbed, n = SECRET_PAT.subn("[redacted-secret]", text)
        out.append((name, scrubbed, n))
    return out


def main():
    dry = "--dry" in sys.argv
    items = collect()
    total = sum(len(t.encode("utf-8")) for _, t, _ in items)
    print("files=%d total=%.1fKB" % (len(items), total / 1024))
    for name, _, n in items:
        if n:
            print("  scrubbed %-28s %d 处" % (name, n))
    if dry:
        return 0

    head = call("/git/ref/heads/main")
    parent = head["object"]["sha"]
    base_tree = call("/git/commits/" + parent)["tree"]["sha"]

    entries = []
    for name, text, _ in items:
        blob = call("/git/blobs", "POST", {
            "content": base64.b64encode(text.encode("utf-8")).decode("ascii"),
            "encoding": "base64",
        })
        entries.append({
            "path": "tools/" + name,
            "mode": "100644",
            "type": "blob",
            "sha": blob["sha"],
        })

    tree = call("/git/trees", "POST", {"base_tree": base_tree, "tree": entries})
    commit = call("/git/commits", "POST", {
        "message": "tools: 同步 %d 个脚本" % len(items),
        "tree": tree["sha"],
        "parents": [parent],
    })
    call("/git/refs/heads/main", "PATCH", {"sha": commit["sha"]})

    msg = "pushed tools/ %d files commit=%s" % (len(items), commit["sha"][:8])
    print(msg)
    note(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
