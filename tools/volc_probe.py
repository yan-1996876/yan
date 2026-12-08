import json, subprocess, sys

APP = "9241996475"
KEY = open(r"C:\Users\Administrator\.dsh\secrets\volc.txt", encoding="utf-8").read().split("\n")[1].strip()
URL = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"

CANDIDATES = [
    "zh_female_vv_uranus_bigtts",
    "zh_female_xiaohe_uranus_bigtts",
    "zh_female_zhixing_uranus_bigtts",
    "zh_female_wanwanxiaohe_bigtts",
    "zh_female_sajiaonvyou_uranus_bigtts",
    "zh_female_gaolengyujie_uranus_bigtts",
    "zh_female_shuangkuaisisi_uranus_bigtts",
    "zh_female_cancan_uranus_bigtts",
    "zh_female_tianmeixiaoyuan_uranus_bigtts",
    "zh_female_mizai_uranus_bigtts",
]

def probe(sp):
    body = json.dumps({
        "user": {"uid": "yan"},
        "req_params": {"text": "你好。", "speaker": sp,
                       "audio_params": {"format": "mp3", "sample_rate": 24000}},
    })
    p = subprocess.run(["curl", "-s", "-m", "20", URL,
                        "-H", "Authorization: Bearer " + KEY,
                        "-H", "X-Api-App-Id: " + APP,
                        "-H", "X-Api-Resource-Id: seed-tts-2.0",
                        "-H", "Content-Type: application/json",
                        "-d", body], capture_output=True)
    first = p.stdout.decode("utf-8", "replace").strip().split("\n")[0]
    try:
        j = json.loads(first)
    except Exception:
        return "PARSE:" + first[:60]
    if j.get("code") == 0:
        return "OK"
    return "%s %s" % (j.get("code"), str(j.get("message"))[:60])

for sp in CANDIDATES:
    print(sp, "->", probe(sp), flush=True)
