# -*- coding: utf-8 -*-
"""在平板抖音「推荐」流里连刷并记录每条：作者 / 文案 / 赞 / 评。

用法： tools/py.cmd tools/feed_rec.py 10 [起始文件]
要点：滑完不能立刻读——抖音换页是异步的，会读到上一条（今天在电脑端就栽在这）。
      所以滑动后轮询 dump，直到文案变了才记录。
"""
import json
import os
import re
import subprocess
import sys
import time

ADB = os.path.expandvars(
    r"%LOCALAPPDATA%\Microsoft\WinGet\Packages"
    r"\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe")
TAB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tab.py")
PY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "py.cmd")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tmp", "rec-feed.jsonl")


def adb(*a):
    env = dict(os.environ, MSYS2_ARG_CONV_EXCL="*")
    return subprocess.run([ADB, *a], capture_output=True, env=env, timeout=60)


def dump():
    p = subprocess.run([PY, TAB, "dump"], capture_output=True, timeout=90)
    return p.stdout.decode("utf-8", "replace").splitlines()


def parse(lines):
    """从 dump 行里取：文案（视频下方最长的一句）、作者、赞、评。"""
    desc = author = like = comment = ""
    for i, ln in enumerate(lines):
        m = re.search(r"喜欢([\d.]+万?)，按钮", ln)
        if m and not like:
            like = m.group(1)
        m = re.search(r"评论([\d.]+万?)，按钮", ln)
        if m and not comment:
            comment = m.group(1)
        if ln.startswith("关注") and not author:
            rest = ln[2:].strip()
            if rest and not rest.startswith(("，", "按钮")) and "按钮" not in rest:
                author = rest
    # 文案：跳过固定按钮词，取第一条较长且不是作者名的
    skip = {"视频", "关注", "进度条", "推荐", "精选", "朋友", "消息", "我", "首页"}
    for ln in lines[:40]:
        t = ln.strip()
        if len(t) < 6 or t in skip or t == author:
            continue
        if "按钮" in t or "未选中" in t or "收藏" in t or t.startswith(("未点赞", "已点赞", "评论", "分享", "音乐", "弹幕")):
            continue
        if t.strip("ㅤ ") == "":
            continue
        desc = t
        break
    return {"author": author, "desc": desc, "like": like, "comment": comment}


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    out = sys.argv[2] if len(sys.argv) > 2 else OUT
    rows = []
    prev = None
    tries = 0
    while len(rows) < n and tries < n * 8:
        tries += 1
        cur = parse(dump())
        if not cur["desc"] or cur["desc"] == prev:
            adb("shell", "input", "swipe", "800", "1650", "800", "750", "260")
            time.sleep(1.6)
            continue
        rows.append(cur)
        prev = cur["desc"]
        print(json.dumps(cur, ensure_ascii=False))
        adb("shell", "input", "swipe", "800", "1650", "800", "750", "260")
        time.sleep(1.6)
    with open(out, "a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("saved", len(rows), "->", out)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    main()
