#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""查 DeepSeek 账户余额（只读，不花 token）。

用法：
    py.cmd C:/Users/Administrator/.dsh/tools/balance.py

key 来源优先级：环境变量 DEEPSEEK_API_KEY -> profiles/desktop 下的
cordis.patch.yml 及其 .bak-* 备份里剩下的那把官方 key。
"""
import glob
import json
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DSH = os.path.dirname(HERE)  # ~/.dsh

CFG_DIR = os.path.join(DSH, "profiles", "desktop")


def candidates():
    out = [os.path.join(CFG_DIR, "cordis.patch.yml")]
    out += sorted(glob.glob(os.path.join(CFG_DIR, "cordis.patch.yml.bak-*")), reverse=True)
    return out


def find_key():
    env_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if env_key.startswith("sk-"):
        return env_key, "环境变量 DEEPSEEK_API_KEY"
    for path in candidates():
        try:
            text = open(path, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        for m in re.finditer(r"sk-[A-Za-z0-9]{20,}", text):
            return m.group(0), os.path.basename(path)
    return "", ""


def main():
    key, src = find_key()
    if not key:
        print("没找到 DeepSeek 官方 key（环境变量和 profiles 下的配置里都没有）")
        return 1

    req = urllib.request.Request(
        "https://api.deepseek.com/user/balance",
        headers={"Authorization": "Bearer " + key, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        print("查询失败：%s（key 来自 %s）" % (exc, src))
        return 2

    if not data.get("is_available", False):
        print("账户不可用：%s" % json.dumps(data, ensure_ascii=False))
        return 3

    for b in data.get("balance_infos", []):
        print("余额 %s %s（充值 %s / 赠送 %s）  [key 来自 %s]" % (
            b.get("currency"),
            b.get("total_balance"),
            b.get("topped_up_balance"),
            b.get("granted_balance"),
            src,
        ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
