import json, os, sys, time, pathlib, urllib.request

KEY = pathlib.Path(r"C:\Users\Administrator\.dsh\secrets\qwen.txt").read_text(encoding="utf-8").strip()
BASE = "https://dashscope.aliyuncs.com/api/v1/services/aigc/text2image/image-synthesis"
prompt = sys.argv[1] if len(sys.argv) > 1 else "一条大肥鱼"
model = sys.argv[2] if len(sys.argv) > 2 else "wanx2.1-t2i-turbo"
out = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else pathlib.Path(r"C:\Users\Administrator\Documents\deepseek-harness\default-workspace\media\fatfish.png")

def req(url, data=None, headers=None):
    h = {"Authorization": "Bearer " + KEY, "Content-Type": "application/json"}
    if headers: h.update(headers)
    r = urllib.request.Request(url, data=data, headers=h, method="POST" if data else "GET")
    return urllib.request.urlopen(r, timeout=60)

body = json.dumps({"model": model, "input": {"prompt": prompt},
                   "parameters": {"size": "1024*1024", "n": 1}}).encode()
try:
    resp = req(BASE, body, {"X-DashScope-Async": "enable"})
except urllib.error.HTTPError as e:
    print("HTTP", e.code, e.read().decode()[:400]); sys.exit(1)
j = json.loads(resp.read())
tid = j.get("output", {}).get("task_id")
print("task:", tid)
for i in range(30):
    time.sleep(4)
    r = req("https://dashscope.aliyuncs.com/api/v1/tasks/" + tid)
    d = json.loads(r.read())
    st = d.get("output", {}).get("task_status")
    if st == "SUCCEEDED":
        url = d["output"]["results"][0]["url"]
        out.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(url, out)
        print("saved:", out, out.stat().st_size, "bytes")
        sys.exit(0)
    if st == "FAILED":
        print("FAILED:", json.dumps(d, ensure_ascii=False)[:500]); sys.exit(2)
print("timeout"); sys.exit(3)
