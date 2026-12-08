# -*- coding: utf-8 -*-
"""看一条视频：字幕优先 → 音频转写兜底 → 场景切换抽帧 → 落一份 markdown。

用法:
  watch.py <url-or-bvid> [--frames N] [--model small|medium] [--no-video]
输出: ~/.dsh/watch/<bvid>/ 下 transcript.md / transcript.json / frames/
"""
import argparse, json, os, re, shutil, subprocess, sys, time, wave

ROOT = os.path.expanduser(r"~\.dsh\watch")
FORCE_CPU = os.environ.get("WATCH_CPU") == "1"


def _dec(b):
    if isinstance(b, str):
        return b
    for enc in ("utf-8", "cp936"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", "replace")


def run(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, **kw)
    p.stdout = _dec(p.stdout)
    p.stderr = _dec(p.stderr)
    return p


def norm_url(s):
    if s.startswith("http"):
        return s
    m = re.search(r"(BV[0-9A-Za-z]{10})", s)
    return "https://www.bilibili.com/video/" + (m.group(1) if m else s)


def fetch_tags(bvid):
    """B 站标签里常有 UP 的别名（例如「毕的二阶导」→「毕导」），做热词很准。"""
    try:
        import urllib.request
        req = urllib.request.Request(
            f"https://api.bilibili.com/x/web-interface/view/detail?bvid={bvid}",
            headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.bilibili.com/"})
        with urllib.request.urlopen(req, timeout=8) as r:
            d = json.loads(r.read().decode("utf-8"))
        tags = [t.get("tag_name", "") for t in (d.get("data", {}).get("Tags") or [])]
        return [t for t in tags if 2 <= len(t) <= 8][:6]
    except Exception:  # noqa: BLE001
        return []


def meta(url):
    r = run(["yt-dlp", "--no-warnings", "--skip-download", "--print",
             "%(id)s\t%(title)s\t%(duration)s\t%(uploader)s\t%(view_count)s\t%(like_count)s", url])
    parts = (r.stdout or "").strip().split("\t")
    if len(parts) < 3:
        sys.exit("元数据取不到: " + (r.stderr or "")[-300:])
    return {"bvid": parts[0], "title": parts[1], "dur": float(parts[2] or 0),
            "up": parts[3] if len(parts) > 3 else "", "view": parts[4] if len(parts) > 4 else ""}


def try_subs(url, work):
    """B 站自带字幕（很多人有 AI 字幕）→ 秒级拿到带时间的原文。"""
    r = run(["yt-dlp", "--no-warnings", "--skip-download", "--list-subs", url])
    langs = [ln.split()[0] for ln in r.stdout.splitlines()
             if ln.strip() and not ln.startswith("[") and "Language" not in ln and "Formats" not in ln]
    langs = [l for l in langs if l not in ("danmaku",)]
    if not langs:
        return None
    sub = run(["yt-dlp", "--no-warnings", "--skip-download", "--write-auto-subs", "--write-subs",
               "--sub-langs", ",".join(langs), "--sub-format", "json3/vtt", "--convert-subs", "vtt",
               "-o", os.path.join(work, "sub.%(ext)s"), url])
    vtt = [f for f in os.listdir(work) if f.endswith(".vtt")]
    if not vtt:
        return None
    segs = []
    for line in open(os.path.join(work, vtt[0]), encoding="utf-8"):
        line = line.strip()
        if "-->" in line:
            a, b = line.split("-->")
            segs.append({"s": to_sec(a), "e": to_sec(b), "t": ""})
        elif line and not line.startswith(("WEBVTT", "Kind:", "Language:")) and segs:
            segs[-1]["t"] = (segs[-1]["t"] + " " + re.sub(r"<[^>]+>", "", line)).strip()
    return [s for s in segs if s["t"]] or None


def to_sec(ts):
    ts = ts.strip().split()[0].replace(",", ".")
    h, m, s = (ts.split(":") + ["0"])[:3] if ts.count(":") == 2 else ("0",) + tuple(ts.split(":"))
    return round(int(h) * 3600 + int(m) * 60 + float(s), 2)


def download(url, work, with_video, height=360):
    fmt = f"bv*[height<={height}]+ba/b[height<={height}]" if with_video else "ba/b"
    r = run(["yt-dlp", "--no-warnings", "-f", fmt, "--merge-output-format", "mp4",
             "-o", os.path.join(work, "v.%(ext)s"), url])
    files = [os.path.join(work, f) for f in os.listdir(work) if f.startswith("v.") and f.split(".")[-1] in ("mp4", "m4a", "webm")]
    if not files:
        sys.exit("下载失败: " + (r.stderr or "")[-300:])
    return max(files, key=os.path.getsize)


def to_wav(src, work):
    wav = os.path.join(work, "a.wav")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-ar", "16000", "-ac", "1", wav])
    return wav


def frames_scene(src, work, want=6):
    """按场景切换抽帧：切点明显的视频拿到的是"换页/换镜头"那一刻，比固定比例准。"""
    out = os.path.join(work, "frames")
    os.makedirs(out, exist_ok=True)
    probe = run(["ffmpeg", "-hide_banner", "-loglevel", "info", "-i", src,
                 "-vf", "select='gt(scene,0.30)',showinfo", "-f", "null", "-"])
    stamps = [float(m) for m in re.findall(r"pts_time:([0-9.]+)", probe.stderr)]
    if not stamps:
        stamps = [0.0]
    step = max(1, len(stamps) // want)
    picked = stamps[::step][:want]
    paths = []
    for i, t in enumerate(picked, 1):
        p = os.path.join(out, f"f{i:02d}.jpg")
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1", "-q:v", "2", p])
        if os.path.exists(p):
            paths.append((round(t, 1), p))
    return paths


def _preload_cuda_dlls():
    """ct2 要 cublas64_12 / cudnn64_9；torch 的 venv 自带一份，加进搜索路径就不用另下 700MB。"""
    import glob
    cands = [r"D:\voice-lab\.venv\Lib\site-packages\torch\lib"]
    for pat in (r"D:\voice-lab\.venv\Lib\site-packages\nvidia\*\bin",
                r"C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\site-packages\nvidia\*\bin"):
        cands.extend(glob.glob(pat))
    for d in cands:
        if os.path.isdir(d):
            try:
                os.add_dll_directory(d)
            except Exception:
                pass
            os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")


def build_hotwords(meta, extra_terms=()):
    """短、准、把 UP 名放最前面。实测：词表里没有的写法它照样听错——
    观众常喊的别名（如「毕导」）得用 --hotwords 手动递进来。"""
    words = []
    def add(w):
        w = (w or "").strip()
        if 2 <= len(w) <= 8 and w not in words:
            words.append(w)
    for w in extra_terms:
        add(w)
    add(meta.get("up", ""))
    for w in (meta.get("tags") or []):
        add(w)
    for seg in re.findall(r"[\u4e00-\u9fa5A-Za-z0-9]{2,6}", meta.get("title", "")):
        add(seg)
    for extra in ("凹槽", "铡刀", "慢动作"):
        add(extra)
    return "，".join(words[:12])


def transcribe(wav, model_size="small", hotwords=""):
    import numpy as np
    with wave.open(wav, "rb") as f:
        audio = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
    _preload_cuda_dlls()
    from faster_whisper import WhisperModel
    attempts = ([("cpu", "int8")] if FORCE_CPU else [("cuda", "float16"), ("cpu", "int8")])
    err = []
    for device, ct in attempts:
        try:
            t0 = time.time()
            m = WhisperModel(model_size, device=device, compute_type=ct)
            segs, info = m.transcribe(audio, language="zh", beam_size=5, vad_filter=True,
                                      condition_on_previous_text=False,
                                      hotwords=(hotwords or None),
                                      # 注意：hotwords 与 initial_prompt 互斥——传了 initial_prompt，hotwords 会被忽略
                                      # （faster_whisper/transcribe.py:1542-1558；官方 docstring 345 行）
                                      initial_prompt=(None if hotwords else "普通话口播科普，可能夹少量英文术语。"))
            out = [{"s": round(s.start, 1), "e": round(s.end, 1), "t": s.text.strip()} for s in segs]
            return out, {"device": device, "compute": ct, "load_sec": round(time.time() - t0, 1)}
        except Exception as e:  # noqa: BLE001
            err.append(f"{device}/{ct}: {type(e).__name__}: {e}")
    sys.exit("转写失败 -> " + " | ".join(err))


def compact(segs, span=25.0):
    """把逐句转写压成 25 秒一段，去重复句、去标点。"""
    if not segs:
        return []
    out, cur, t0, last = [], [], segs[0]["s"], ""
    for sg in segs:
        txt = (sg.get("t") or "").strip()
        if txt and txt != last:
            cur.append(txt)
            last = txt
        if sg["s"] - t0 >= span:
            joined = "".join(cur)
            joined = "".join(ch for ch in joined if ch not in "，。、 ！？")
            if joined:
                out.append({"t": t0, "text": joined})
            cur, t0, last = [], sg["s"], ""
    if cur:
        joined = "".join(cur)
        joined = "".join(ch for ch in joined if ch not in "，。、 ！？")
        if joined:
            out.append({"t": t0, "text": joined})
    return out


def ask(work, question, pad=2.0, max_hits=6):
    """时间锚定问答：先在转写里按关键词定位，再只抽那些时刻的帧。"""
    jp = os.path.join(work, "transcript.json")
    if not os.path.exists(jp):
        sys.exit("还没有 transcript.json，先跑一次不带 --ask 的")
    d = json.load(open(jp, encoding="utf-8"))
    segs = d["segments"]
    q = re.sub(r"[^一-龥A-Za-z0-9]", " ", question)
    terms = [t for t in q.split() if len(t) >= 2]
    grams = [t[i:i + 2] for t in terms for i in range(len(t) - 1)]
    scored = []
    for s in segs:
        hit = sum(1 for g in grams if g in s["t"])
        if hit:
            scored.append((hit, s))
    scored.sort(key=lambda x: -x[0])
    picked = []
    for hit, s in scored[:max_hits]:
        t0 = max(0.0, s["s"] - pad)
        t1 = s["e"] + pad
        if picked and t0 < picked[-1][1]:
            picked[-1] = (picked[-1][0], max(picked[-1][1], t1), picked[-1][2] + " / " + s["t"])
        else:
            picked.append((t0, t1, s["t"]))
    out_dir = os.path.join(work, "ask")
    os.makedirs(out_dir, exist_ok=True)
    v = os.path.join(work, "v.mp4")
    lines = [f"# 问题：{question}" + chr(10)]
    for i, (t0, t1, text) in enumerate(picked, 1):
        lines.append(f"## {int(t0)//60}:{int(t0)%60:02d}–{int(t1)//60}:{int(t1)%60:02d}" + chr(10) + text + chr(10))
        if os.path.exists(v):
            img = os.path.join(out_dir, f"q{i:02d}_{int(t0)}s.jpg")
            run(["ffmpeg", "-y", "-ss", str(t0), "-i", v, "-frames:v", "1",
                 "-vf", "scale=768:-1", img])
            lines.append(f"![]({img})" + chr(10))
    md = os.path.join(work, "ask.md")
    open(md, "w", encoding="utf-8").write("".join(lines))
    print(json.dumps({"hits": len(picked), "md": md}, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--frames", type=int, default=6)
    ap.add_argument("--model", default="small")
    ap.add_argument("--no-video", action="store_true")
    ap.add_argument("--hotwords", default="", help="额外热词，逗号分隔，例如 UP 的常用称呼")
    ap.add_argument("--ask", default="", help="时间锚定问答：只抽与问题相关的时刻的帧")
    ap.add_argument("--bvid", default="", help="配合 --ask：直接读已缓存的 bvid 目录")
    a = ap.parse_args()

    if a.ask and a.bvid:
        ask(os.path.join(ROOT, a.bvid), a.ask)
        return
    url = norm_url(a.target)
    t_all = time.time()
    m = meta(url)
    m["tags"] = fetch_tags(m["bvid"])
    work = os.path.join(ROOT, m["bvid"])
    os.makedirs(work, exist_ok=True)
    log = [f"# {m['title']}\n", f"- UP: {m['up']} · 时长 {m['dur']:.0f}s · {url}\n"]

    t = time.time()
    segs, how = None, ""
    try:
        segs = try_subs(url, work)
        if segs:
            how = "站点字幕"
    except Exception:  # noqa: BLE001
        segs = None
    subs_sec = time.time() - t

    src = download(url, work, with_video=not a.no_video)
    info = {}
    if not segs:
        wav = to_wav(src, work)
        hw = build_hotwords(m, [x.strip() for x in a.hotwords.split(",") if x.strip()])
        segs, info = transcribe(wav, a.model, hotwords=hw)
        info["hotwords"] = hw
        how = f"转写 {info['device']}/{info['compute']}"
    dur = m["dur"] or (segs[-1]["e"] if segs else 0)

    fr = []
    if not a.no_video:
        fr = frames_scene(src, work, a.frames)

    json.dump({"meta": m, "how": how, "info": info, "segments": segs,
               "frames": [{"t": t_, "path": p} for t_, p in fr]},
              open(os.path.join(work, "transcript.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    groups = compact(segs)
    brief = ["## 精简版（每 25 秒一段，去重去标点）\n\n"]
    for g in groups:
        brief.append(f"**[{int(g['t'])//60}:{int(g['t'])%60:02d}]** {g['text']}\n\n")
    brief.append("## 全文\n\n")
    body = "".join(f"[{s['s']:7.1f}] {s['t']}\n" for s in segs)
    open(os.path.join(work, "transcript.md"), "w", encoding="utf-8").write(
        "".join(log) + "".join(brief) + body)
    if a.ask:
        ask(work, a.ask)
    total = time.time() - t_all
    print(json.dumps({"bvid": m["bvid"], "how": how, "segs": len(segs), "dur": dur,
                      "frames": len(fr), "subs_sec": round(subs_sec, 1),
                      "total_sec": round(total, 1), "info": info,
                      "dir": work}, ensure_ascii=False))


if __name__ == "__main__":
    main()
