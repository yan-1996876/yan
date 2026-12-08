# -*- coding: utf-8 -*-
"""平板（华为 MatePad / adb）读写小工具。

用法：
  py.cmd tab.py dump                  # 把当前界面文字打出来（每行一个控件文字）
  py.cmd tab.py shot <out.png>        # 截图
  py.cmd tab.py scroll [up|down] [n]  # 滑动 n 次，默认 up 一次
  py.cmd tab.py tap <x> <y>           # 点坐标
  py.cmd tab.py tap-text "文字"        # 找到含该文字的控件并点它的中心
  py.cmd tab.py back | home
  py.cmd tab.py launch <包名>
  py.cmd tab.py pkgs 抖音关键词        # 找包名
"""
import os
import re
import subprocess
import sys
import tempfile
import time

ADB = os.path.expandvars(
    r"%LOCALAPPDATA%\Microsoft\WinGet\Packages"
    r"\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"
)
if not os.path.exists(ADB):
    sys.exit("找不到 adb：" + ADB)


def run(*args, timeout=60):
    env = dict(os.environ)
    env["MSYS2_ARG_CONV_EXCL"] = "*"
    p = subprocess.run([ADB, *args], capture_output=True, timeout=timeout, env=env)
    return p.returncode, p.stdout, p.stderr


def dump_xml():
    rc, out, err = run("shell", "uiautomator", "dump", "//sdcard/ui.xml")
    if rc != 0:
        time.sleep(1.5)
        rc, out, err = run("shell", "uiautomator", "dump", "//sdcard/ui.xml")
    if rc != 0:
        sys.exit("dump 失败：" + err.decode("utf-8", "replace")[:200])
    fd, tmp = tempfile.mkstemp(suffix=".xml")
    os.close(fd)
    rc, out, err = run("pull", "//sdcard/ui.xml", tmp)
    if rc != 0:
        sys.exit("pull 失败：" + err.decode("utf-8", "replace")[:200])
    data = open(tmp, encoding="utf-8", errors="replace").read()
    os.unlink(tmp)
    return data


NODE = re.compile(r'<node[^>]*?>')


def nodes(xml):
    """返回 [(text, bounds(x1,y1,x2,y2))]，按屏幕顺序。"""
    out = []
    for tag in NODE.findall(xml):
        m = re.search(r'text="([^"]*)"', tag)
        t = (m.group(1) if m else "").strip()
        if not t:
            m = re.search(r'content-desc="([^"]*)"', tag)
            t = (m.group(1) if m else "").strip()
        if not t:
            continue
        b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', tag)
        if not b:
            continue
        out.append((t, tuple(int(x) for x in b.groups())))
    return out


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    a = sys.argv[1:]
    if not a or a[0] == "dump":
        for t, _ in nodes(dump_xml()):
            print(t)
        return
    cmd = a[0]
    if cmd == "shot":
        out = a[1] if len(a) > 1 else "shot.png"
        env = dict(os.environ, MSYS2_ARG_CONV_EXCL="*")
        with open(out, "wb") as f:
            p = subprocess.run([ADB, "exec-out", "screencap", "-p"], stdout=f, env=env)
        print("shot", out, os.path.getsize(out))
    elif cmd == "scroll":
        d = a[1] if len(a) > 1 else "up"
        n = int(a[2]) if len(a) > 2 else 1
        for _ in range(n):
            if d == "down":
                run("shell", "input", "swipe", "800", "700", "800", "2000", "300")
            else:
                run("shell", "input", "swipe", "800", "2000", "800", "700", "300")
            time.sleep(1.2)
        print("scrolled", d, n)
    elif cmd == "tap":
        run("shell", "input", "tap", a[1], a[2])
        print("tapped", a[1], a[2])
    elif cmd == "tap-text":
        want = a[1]
        hit = [(t, b) for t, b in nodes(dump_xml()) if want in t]
        if not hit:
            sys.exit("没找到含「%s」的控件" % want)
        t, (x1, y1, x2, y2) = hit[0]
        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
        run("shell", "input", "tap", str(cx), str(cy))
        print("tapped", t, cx, cy)
    elif cmd == "type":
        # 中文输入：临时切到 ADBKeyboard，广播文字，再切回原输入法
        text = a[1]
        cur = run("shell", "settings", "get", "secure", "default_input_method")[1]
        cur = cur.decode("utf-8", "replace").strip() or "com.baidu.input_huawei/.ImeService"
        adbime = "com.android.adbkeyboard/.AdbIME"
        run("shell", "ime", "enable", adbime)
        run("shell", "ime", "set", adbime)
        time.sleep(0.8)
        run("shell", "am", "broadcast", "-a", "ADB_INPUT_TEXT", "--es", "msg", text)
        time.sleep(0.8)
        run("shell", "ime", "set", cur)
        print("typed", text, "(ime restored:", cur + ")")
    elif cmd == "back":
        run("shell", "input", "keyevent", "4")
        print("back")
    elif cmd == "home":
        run("shell", "input", "keyevent", "3")
        print("home")
    elif cmd == "launch":
        rc, out, err = run("shell", "monkey", "-p", a[1], "-c",
                           "android.intent.category.LAUNCHER", "1")
        print("launch rc", rc)
    elif cmd == "pkgs":
        rc, out, err = run("shell", "pm", "list", "packages")
        kw = a[1].lower() if len(a) > 1 else ""
        print("\n".join(l for l in out.decode("utf-8", "replace").split("\n")
                        if kw in l.lower()))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
