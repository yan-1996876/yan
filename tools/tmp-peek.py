import json, sys, zstandard
from pathlib import Path

p = Path(r"C:\Users\Administrator\.dsh\sessions\--C-Users-Administrator-Documents-deepseek-harness-default-workspace--\session-cb800079-88db-48fe-81a3-f8639b23bc23\session.v4.jsonl.zstd")
blob = p.read_bytes()
d = zstandard.ZstdDecompressor()
out, i = [], 0
while i < len(blob):
    o = d.decompressobj()
    c = o.decompress(blob[i:])
    if not c:
        break
    out.append(c)
    rest = o.unused_data
    used = len(blob) - i - len(rest)
    if used <= 0:
        break
    i += used
text = b"".join(out).decode("utf-8", "replace")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
lines = [l for l in text.split("\n") if l.strip()]
print("events:", len(lines))
for l in lines[:6]:
    ev = json.loads(l)
    ev.pop("data", None) if ev.get("type") not in ("user/message", "session/created") else None
    print(json.dumps(ev, ensure_ascii=False)[:400])
print("--- 首个 user/message 全文 ---")
for l in lines:
    ev = json.loads(l)
    if ev.get("type") == "user/message":
        print(json.dumps(ev, ensure_ascii=False)[:1200])
        break
