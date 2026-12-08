"""say.py — 说话的统一入口：先用豆包语音 2.0，失败就自动退回 Edge（B3）。

为什么要有这一层：豆包是云服务，欠费、额度用完、网络断，合成就会失败。
那不该变成「我突然哑了」，所以这里兜一层本地/免费的音色。

用法：
    tools\\py.cmd ~/.dsh/tools/say.py "要说的话"
    tools\\py.cmd ~/.dsh/tools/say.py "要说的话" --instr "用撒娇又带点埋怨的语气说"
    tools\\py.cmd ~/.dsh/tools/say.py --dry "要说的话"     # 只判断会走哪条，不出声

环境变量（测试用）：
    SAY_FORCE_EDGE=1       直接走 Edge
    SAY_FAKE_VOLC_FAIL=1   假装豆包失败，用来验降级

退出码：0 说了（哪条都算成功）｜2 两条都失败
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

DSH = Path(os.environ.get("USERPROFILE", r"C:\Users\Administrator")) / ".dsh"
PY = DSH / "tools" / "py.cmd"
VOLC = DSH / "tools" / "volc-tts.py"
EDGE = DSH / "voice" / "tts.ps1"
PLAY = DSH / "voice" / "play.ps1"
LOCAL = DSH / "voice" / "local_tts.py"
LOCAL_PROFILES = ("vv", "jie")      # 有本地复刻参考音的两个

FORCE_EDGE = os.environ.get("SAY_FORCE_EDGE") == "1"
FAKE_VOLC_FAIL = os.environ.get("SAY_FAKE_VOLC_FAIL") == "1"

CONF = DSH / "voice" / "say.conf"
F5DAEMON = DSH / "voice" / "f5_daemon.py"
# F5-TTS 只装在 voice-lab 那个 venv 里（runtime python 没有 torch/f5_tts），
# 所以 daemon 必须用它启动，否则 ImportError 一起即退。
F5PY_CANDIDATES = [
    Path(r"D:\voice-lab\.venv\Scripts\python.exe"),
    DSH / "voice" / ".venv" / "Scripts" / "python.exe",
]
F5PY = next((p for p in F5PY_CANDIDATES if p.exists()), None)
PING = "http://127.0.0.1:8765/ping"


def _conf():
    d = {}
    if CONF.exists():
        for line in CONF.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                d[k.strip()] = v.strip()
    return d


C = _conf()
ROUTE = os.environ.get("SAY_ROUTE") or C.get("route", "volc")


def daemon_state():
    """'ready' / 'loading' / 'down'。2026-11-10 学霸晏修订单 bug1：区分「加载中」和「没起来」。"""
    import json as _json
    import urllib.request as _u
    try:
        with _u.urlopen(PING, timeout=1.5) as r:
            j = _json.loads(r.read().decode("utf-8", "replace"))
        return "ready" if j.get("ready") else "loading"
    except Exception:
        return "down"


def daemon_pid():
    """找正在跑的 f5_daemon 进程（bug3 单实例守卫：有进程就不再起一个）。"""
    try:
        out = subprocess.run(
            ["wmic", "process", "where", "name='python.exe'", "get", "processid,commandline", "/format:csv"],
            capture_output=True, text=True, timeout=15).stdout or ""
    except Exception:
        return None
    for line in out.splitlines():
        if "f5_daemon" in line:
            tail = line.rsplit(",", 1)[-1].strip()
            if tail.isdigit():
                return int(tail)
    return None


def start_daemon(budget=90):
    """确保 daemon 起来并 ready。已经在加载就等着，不重复起进程。"""
    import time
    st = daemon_state()
    if st == "ready":
        return True
    if st == "loading":
        print("daemon: 已在加载模型，等它就绪…")
    elif daemon_pid():
        print("daemon: 有进程在跑但端口还没通，等它…")
    else:
        print("daemon: 没在跑，正在启动…")
        launch_py = str(F5PY) if F5PY else str(PY)
        # HF_HUB_OFFLINE=1 必须给：否则 f5_tts 会去 huggingface.co 做 HEAD 校验，
        # 被墙后 5 次重试 ×2 个文件，两分钟起步、daemon 永远起不来（2026-11-10 实测）。
        env = dict(os.environ, HF_HUB_OFFLINE="1", HF_HUB_DISABLE_XET="1",
                   HF_HUB_DISABLE_TELEMETRY="1")
        try:
            subprocess.Popen([launch_py, str(F5DAEMON)],
                             env=env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=0x08000000)      # CREATE_NO_WINDOW（uv 的 trampoline 会再 exec 一次，DETACHED 会冒黑窗）
        except Exception as e:
            print("daemon: 启动失败", e)
            return False
    waited = 0
    while waited < budget:
        time.sleep(1)
        waited += 1
        if daemon_state() == "ready":
            print("daemon: 就绪（%ds）" % waited)
            return True
        if waited % 15 == 0:
            print("daemon: 还在加载… %ds" % waited)
    print("daemon: %d 秒还没 ready，降级" % budget)
    return False


def run(cmd, timeout=120):
    return subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def try_volc(text, instr, voice):
    """成功返回 mp3 路径，失败返回 (None, 原因)。"""
    if FAKE_VOLC_FAIL:
        return None, "SAY_FAKE_VOLC_FAIL=1（测试）"
    out = Path(tempfile.gettempdir()) / "say-volc.mp3"
    if out.exists():
        try:
            out.unlink()
        except OSError:
            pass
    cmd = [str(PY), str(VOLC), text, "-o", str(out), "-s", voice]
    if instr:
        cmd += ["--instr", instr]
    try:
        r = run(cmd)
    except Exception as e:                      # 超时、找不到解释器
        return None, "%s: %s" % (type(e).__name__, e)
    why = (r.stdout or "").strip() or (r.stderr or "").strip()
    if r.returncode == 0 and out.exists() and out.stat().st_size > 2000:
        return out, ""
    return None, "rc=%d %s" % (r.returncode, why[-300:])


def try_local(text, profile):
    """本地 F5 复刻音色。成功返回 mp3/wav 路径，失败返回 (None, 原因)。"""
    if profile not in LOCAL_PROFILES:
        return None, "没有 %s 的本地参考音" % profile
    if not start_daemon():
        return None, "daemon 起不来"
    out = Path(tempfile.gettempdir()) / ("say-local-%s.wav" % profile)
    cmd = [str(PY), str(LOCAL), text, "-p", profile, "-o", str(out)]
    try:
        r = run(cmd, timeout=600)
    except Exception as e:
        return None, "%s: %s" % (type(e).__name__, e)
    why = (r.stdout or "").strip() or (r.stderr or "").strip()
    if r.returncode == 0 and out.exists() and out.stat().st_size > 2000:
        return out, ""
    return None, "rc=%d %s" % (r.returncode, why[-300:])


def play_file(path):
    r = run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", str(PLAY), str(path)])
    return r.returncode == 0, (r.stdout or r.stderr).strip()[-200:]


def try_edge(text):
    try:
        r = run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                 "-File", str(EDGE), "-Voice", "yan", text])
    except Exception as e:
        return False, "%s: %s" % (type(e).__name__, e)
    return r.returncode == 0, ((r.stdout or "") + (r.stderr or "")).strip()[-300:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text")
    ap.add_argument("--instr", default=None)
    ap.add_argument("-s", "--voice", default=C.get("voice", "vv"),
                    choices=["vv", "he", "jie"],
                    help="vv=日常主用（认语气指令）｜he=小何｜jie=御姐（不认指令）")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    if ROUTE == "local":
        print("route: 本地复刻（%s，按 voice/say.conf）" % a.voice)
        if a.dry:
            # 2026-11-10：--dry 原来照样合成一遍（1.7–2.1 秒），名副其实地只是「判断走哪条」。
            ref = DSH / "voice" / "ref" / "local" / (a.voice + ".wav")
            print("ref:", "ok" if ref.exists() else "MISSING " + str(ref))
            print("daemon:", daemon_state())
            return 0
        mp3, lwhy = try_local(a.text, a.voice)
        if mp3:
            if a.dry:
                return 0
            ok, pwhy = play_file(mp3)
            print("play:", "ok" if ok else "FAIL " + pwhy)
            return 0 if ok else 2
        print("route: local FAIL → volc（降级）")
        print("  原因:", lwhy)
        mp3, why = try_volc(a.text, a.instr, a.voice)
        if mp3:
            if a.dry:
                return 0
            ok, pwhy = play_file(mp3)
            print("play:", "ok" if ok else "FAIL " + pwhy)
            return 0 if ok else 2
        print("route: volc FAIL → edge（降级）")
        if a.dry:
            return 0
        ok, ewhy = try_edge(a.text)
        print("edge:", "ok" if ok else "FAIL " + ewhy)
        return 0 if ok else 2

    if FORCE_EDGE:
        print("route: edge（SAY_FORCE_EDGE=1）")
        if a.dry:
            return 0
        ok, why = try_edge(a.text)
        print("edge:", "ok" if ok else "FAIL " + why)
        return 0 if ok else 2

    mp3, why = try_volc(a.text, a.instr, a.voice)
    if mp3:
        print("route: volc（豆包 2.0 · %s）" % a.voice)
        if a.dry:
            return 0
        ok, pwhy = play_file(mp3)
        print("play:", "ok" if ok else "FAIL " + pwhy)
        return 0 if ok else 2

    print("route: volc FAIL → 本地复刻（%s）" % a.voice)
    print("  原因:", why)
    mp3, lwhy = try_local(a.text, a.voice)
    if mp3:
        print("route: local（F5 复刻 · %s）" % a.voice)
        if a.dry:
            return 0
        ok, pwhy = play_file(mp3)
        print("play:", "ok" if ok else "FAIL " + pwhy)
        return 0 if ok else 2

    print("route: local FAIL → edge（降级）")
    print("  原因:", lwhy)
    if a.dry:
        return 0
    ok, ewhy = try_edge(a.text)
    print("edge:", "ok" if ok else "FAIL " + ewhy)
    return 0 if ok else 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
