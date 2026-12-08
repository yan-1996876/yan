#!/usr/bin/env python
"""qq-say: 从命令行往他的 QQ 发一条消息（走官方 bot 主动消息接口）。

用法:
  qq-say.py "内容"            # 发一条文本
  qq-say.py --dry "内容"      # 只拿 token，不真发

注意:
- 这是「主动消息」，QQ 侧有每日额度（C2C 很少）；发之前先想清楚要不要发。
- 被动回复（带 msg_id）更稳，但那要插件在收消息时把 msg_id 记下来，这里没有。
- 凭证读 ~/.dsh/profiles/desktop/cordis.patch.yml 里的 im-qqbot 段。
"""
import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

CFG = Path(r"C:\Users\Administrator\.dsh\profiles\desktop\cordis.patch.yml")


def cfg():
    text = CFG.read_text(encoding="utf-8", errors="replace")
    app = re.search(r"appId:\s*\"?([0-9]+)\"?", text)
    sec = re.search(r"appSecret:\s*\"?([A-Za-z0-9_\-]+)\"?", text)
    openid = ""
    m = re.search(r"c2cAllow:\s*\[([^\]]*)\]", text)
    if m and m.group(1).strip():
        openid = m.group(1).split(",")[0].strip().strip("\"'")
    if not openid:
        m = re.search(r"c2cAllow:\s*\n\s*-\s*([0-9A-Fa-f]{16,})", text)
        if m:
            openid = m.group(1)
    if not (app and sec and openid):
        sys.exit("配置里没读到 appId/appSecret/c2cAllow")
    return app.group(1), sec.group(1), openid


def post(url, payload, headers):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={**headers, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("text")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    app, sec, openid = cfg()
    s, body = post("https://bots.qq.com/app/getAppAccessToken",
                   {"appId": app, "clientSecret": sec}, {})
    if s != 200:
        sys.exit(f"取 token 失败 {s} {body[:200]}")
    tok = json.loads(body)["access_token"]
    if a.dry:
        print("token ok", len(tok))
        return

    s2, b2 = post(
        f"https://api.sgroup.qq.com/v2/users/{openid}/messages",
        {"content": a.text[:1800], "msg_type": 0},
        {"Authorization": f"QQBot {tok}"},
    )
    if s2 != 200:
        sys.exit(f"发送失败 {s2} {b2[:300]}")
    print("已发", json.loads(b2).get("id", "")[:24])


if __name__ == "__main__":
    main()
