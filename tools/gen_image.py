# -*- coding: utf-8 -*-
"""调豆包 Seedream 生成头像；失败再退到通义万相。"""
import base64
import json
import pathlib
import sys
import time
import urllib.error
import urllib.request

OUT = pathlib.Path(r"C:/Users/Administrator/.dsh/self/gen")
DBK = pathlib.Path(r"C:/Users/Administrator/.dsh/secrets/doubao.txt")
QK = pathlib.Path(r"C:/Users/Administrator/.dsh/secrets/qwen.txt")


def post(url, key, body, extra=None):
    h = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    if extra:
        h.update(extra)
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=h, method="POST")
    return urllib.request.urlopen(req, timeout=180)


def doubao(prompt, size="1024x1024"):
    key = DBK.read_text(encoding="utf-8").splitlines()[0].strip()
    for model in ("doubao-seedream-4-0-250828", "doubao-seedream-3-0-t2i-250415"):
        try:
            r = post("https://ark.cn-beijing.volces.com/api/v3/images/generations", key,
                     {"model": model, "prompt": prompt, "size": size,
                      "response_format": "b64_json", "watermark": False})
            d = json.loads(r.read())
            b64 = d["data"][0].get("b64_json")
            if b64:
                return model, base64.b64decode(b64)
            u = d["data"][0].get("url")
            if u:
                return model, urllib.request.urlopen(u, timeout=120).read()
        except urllib.error.HTTPError as e:
            print(f"  doubao {model}: HTTP {e.code} {e.read().decode()[:200]}")
        except Exception as e:
            print(f"  doubao {model}: {type(e).__name__} {e}")
    return None, None


def qwen(prompt, size="1024*1024"):
    key = QK.read_text(encoding="utf-8").strip()
    base = "https://dashscope.aliyuncs.com/api/v1/services/aigc/text2image/image-synthesis"
    try:
        r = post(base, key, {"model": "wanx2.1-t2i-turbo", "input": {"prompt": prompt},
                             "parameters": {"size": size, "n": 1}},
                 {"X-DashScope-Async": "enable"})
        tid = json.loads(r.read())["output"]["task_id"]
        for _ in range(30):
            time.sleep(3)
            rq = urllib.request.Request("https://dashscope.aliyuncs.com/api/v1/tasks/" + tid,
                                        headers={"Authorization": "Bearer " + key})
            d = json.loads(urllib.request.urlopen(rq, timeout=60).read())
            st = d["output"].get("task_status")
            if st == "SUCCEEDED":
                u = d["output"]["results"][0]["url"]
                return "wanx2.1", urllib.request.urlopen(u, timeout=120).read()
            if st == "FAILED":
                print("  qwen FAILED", json.dumps(d, ensure_ascii=False)[:200])
                return None, None
    except urllib.error.HTTPError as e:
        print(f"  qwen: HTTP {e.code} {e.read().decode()[:200]}")
    except Exception as e:
        print(f"  qwen: {type(e).__name__} {e}")
    return None, None


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    tag = sys.argv[1]
    prompt = sys.argv[2]
    m, data = doubao(prompt)
    if not data:
        m, data = qwen(prompt)
    if not data:
        print("both failed"); sys.exit(1)
    p = OUT / f"{tag}.png"
    p.write_bytes(data)
    print(f"saved {p} ({len(data)} bytes, {m})")
