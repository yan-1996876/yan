import json, time, urllib.request

def one(nfe, text="热启动测一句。"):
    body = json.dumps({"text": text, "profile": "jie", "nfe": nfe}).encode("utf-8")
    req = urllib.request.Request("http://127.0.0.1:8765/say", data=body,
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=180) as r:
        j = json.loads(r.read().decode("utf-8", "replace"))
    return round((time.time() - t0) * 1000), j.get("sec"), j.get("ok")

for nfe in (32, 16):
    for i in (0, 1):
        ms, sec, ok = one(nfe)
        print("nfe=%d  #%d  %5d ms  audio=%ss  ok=%s" % (nfe, i, ms, sec, ok))
