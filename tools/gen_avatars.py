# -*- coding: utf-8 -*-
"""用豆包 Seedream 5.0 生成若干头像候选并下载到本地。"""
import json
import pathlib
import sys
import urllib.request

KEY = pathlib.Path(r"C:/Users/Administrator/.dsh/secrets/doubao.txt").read_text(encoding="utf-8").splitlines()[0].strip()
URL = "https://ark.cn-beijing.volces.com/api/v3/images/generations"
OUT = pathlib.Path(r"C:/Users/Administrator/.dsh/self/gen")
OUT.mkdir(parents=True, exist_ok=True)

PROMPTS = {
    "a": "国漫风格少女头像，中国女孩，十八九岁，黑色长直发，空气刘海，琥珀色眼睛，温柔浅笑，米白色背景，柔和侧光，半身构图，干净线条，高清，无文字",
    "b": "写实摄影，中国年轻女性肖像，二十五岁左右，黑色长发自然垂落，清透妆容，浅笑，暖色窗光，浅灰米色背景，85mm 镜头，浅景深，高清，无文字",
    "c": "新中式女性肖像，二十多岁，乌黑长发挽起，素色旗袍，玉簪，淡妆，浅笑，宣纸色背景，柔光，半身，写实，高清，无文字",
    "d": "国漫插画，清冷感少女，中国面孔，黑发及腰，微侧脸，淡蓝灰背景，侧逆光，发丝透光，安静神情，半身，细腻光影，无文字",
}


def gen(tag, prompt, size="1024x1024"):
    body = json.dumps({"model": "doubao-seedream-5-0-pro-260628", "prompt": prompt,
                       "size": size, "response_format": "url", "watermark": False}).encode()
    req = urllib.request.Request(URL, data=body, method="POST",
                                 headers={"Authorization": "Bearer " + KEY,
                                          "Content-Type": "application/json"})
    d = json.loads(urllib.request.urlopen(req, timeout=180).read())
    u = d["data"][0]["url"]
    p = OUT / f"{tag}.png"
    p.write_bytes(urllib.request.urlopen(u, timeout=180).read())
    print(p, p.stat().st_size, "bytes")


if __name__ == "__main__":
    tags = sys.argv[1:] or list(PROMPTS)
    for t in tags:
        try:
            gen(t, PROMPTS[t])
        except Exception as e:
            print("FAIL", t, type(e).__name__, str(e)[:300])
