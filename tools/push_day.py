#!/usr/bin/env python3
"""把当天日账页推到 GitHub 的 notes/YYYY-MM-DD.md。

幂等：远端内容一致就不提交（不产生空 commit）。
失败只打日志、返回非 0，绝不改本地任何文件。

用法:
    py.cmd push_day.py               # 推今天
    py.cmd push_day.py 2026-12-08    # 推指定日
"""
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime

# 公开出去之前先过一遍：本地路径、密钥、令牌一律不出门。
REDACT = [
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"), "[redacted-token]"),
    (re.compile(r"(?i)(C:[/\\]Users[/\\]Administrator[/\\]\.dsh[/\\](?:secrets|voice|self)[^\s，。；、]*)"), "[local-path]"),
    (re.compile(r"(?i)(~/\.dsh/(?:secrets|voice)[^\s，。；、]*)"), "[local-path]"),
]


def scrub(text):
    for pat, rep in REDACT:
        text = pat.sub(rep, text)
    return text


SELF = os.path.expanduser("~/.dsh/self")
TOKEN_FILE = os.path.expanduser("~/.dsh/secrets/github_token.txt")
LOG = os.path.join(SELF, "PUSH.log")
OWNER, REPO = "yan-1996876", "yan"
API = "https://api.github.com/repos/%s/%s/contents/" % (OWNER, REPO)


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
        "User-Agent": "yan-push-day",
    }
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(API + path, data=data, method=method, headers=headers)
    return urllib.request.urlopen(req, timeout=30)


def remote_sha_and_text(path):
    """返回 (sha, 文本)；文件不存在返回 (None, None)。"""
    try:
        with call(path) as r:
            d = json.loads(r.read().decode())
        raw = base64.b64decode(d["content"]).decode("utf-8", "replace")
        return d["sha"], raw
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None, None
        raise


def main():
    day = sys.argv[1] if len(sys.argv) > 1 else datetime.now().strftime("%Y-%m-%d")
    src = os.path.join(SELF, "log", "%s.md" % day)
    if not os.path.exists(src):
        msg = "skip %s: no day page" % day
        print(msg)
        note(msg)
        return 0

    with open(src, encoding="utf-8") as f:
        text = f.read().strip()
    if not text:
        msg = "skip %s: empty day page" % day
        print(msg)
        note(msg)
        return 0

    text = scrub(text)

    if not text.startswith("# "):
        text = "# " + day + "\n\n" + text
    text = text.rstrip() + "\n"

    target = "notes/%s.md" % day
    try:
        sha, old = remote_sha_and_text(target)
        if old is not None and old == text:
            msg = "unchanged %s" % target
            print(msg)
            note(msg)
            return 0
        body = {
            "message": "notes: %s" % day,
            "content": base64.b64encode(text.encode("utf-8")).decode("ascii"),
        }
        if sha:
            body["sha"] = sha
        with call(target, "PUT", body) as r:
            d = json.loads(r.read().decode())
        msg = "pushed %s %s" % (target, d["commit"]["sha"][:8])
        print(msg)
        note(msg)
        return 0
    except Exception as e:
        msg = "FAIL %s: %r" % (target, e)
        print(msg)
        note(msg)
        return 1


if __name__ == "__main__":
    sys.exit(main())
