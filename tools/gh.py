#!/usr/bin/env python
"""gh.py — 只走 GitHub 官方通道取源码（不碰 raw.githubusercontent.com）。

用法：
  gh.py file <owner/repo> <path> [--ref REF] [--out FILE]
  gh.py repo <owner/repo> [--ref REF] [--out DIR]
  gh.py probe

file 走 api.github.com/contents（Accept: application/vnd.github.raw）；
repo 走 codeload.github.com 的 tar.gz。
"""
import argparse
import io
import os
import re
import sys
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
CODELOAD = "https://codeload.github.com"
RAW = "https://raw.githubusercontent.com"
UA = "dsh-gh/1.0"


def req(url, headers=None, timeout=25):
    h = {"User-Agent": UA}
    if headers:
        h.update(headers)
    r = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return resp.read(), resp.status, dict(resp.headers)


def die(msg, code=2):
    print(msg, file=sys.stderr)
    return code


def api_file(repo, path, ref=None, token=None):
    url = API + "/repos/" + repo + "/contents/" + path.lstrip("/")
    if ref:
        url += "?ref=" + urllib.parse.quote(ref)
    headers = {"Accept": "application/vnd.github.raw"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data, status, hdrs = req(url, headers)
    return data, hdrs


def codeload_tar(repo, ref):
    if ref.startswith("refs/") or len(ref) == 40:
        tail = ref
    else:
        tail = "refs/heads/" + ref
    url = CODELOAD + "/" + repo + "/tar.gz/" + tail
    data, status, hdrs = req(url, timeout=120)
    return data, hdrs


def extract(data, out):
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
        if hasattr(tarfile, "data_filter"):
            tf.extractall(out, filter="data")
        else:
            tf.extractall(out)


def cmd_file(a):
    token = os.environ.get("GITHUB_TOKEN")
    try:
        data, hdrs = api_file(a.repo, a.path, a.ref, token)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        return die("HTTP %d %s" % (e.code, body), 1)
    if a.out:
        with open(a.out, "wb") as f:
            f.write(data)
        print("%s (%d bytes, remaining=%s)" % (a.out, len(data), hdrs.get("X-RateLimit-Remaining", "?")))
    else:
        sys.stdout.buffer.write(data)
    return 0


def cmd_repo(a):
    started = time.time()
    try:
        data, hdrs = codeload_tar(a.repo, a.ref)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        return die("HTTP %d %s" % (e.code, body), 1)
    os.makedirs(a.out, exist_ok=True)
    extract(data, a.out)
    print("%s (%d bytes, %.2fs)" % (a.out, len(data), time.time() - started))
    return 0


def probe():
    rows = [
        ("api", API, None),
        ("codeload", CODELOAD + "/octocat/Hello-World/tar.gz/refs/heads/master", None),
        ("raw", RAW, None),
    ]
    for name, url, headers in rows:
        t = time.time()
        try:
            req(url, headers, timeout=15)
            print("%-9s ok   %.2fs" % (name, time.time() - t))
        except Exception as e:
            print("%-9s fail %s" % (name, e))
    return 0


RAW_RE = re.compile(r"^https?://raw\.githubusercontent\.com/([^/]+)/([^/]+)/([^/]+)/(.+)$")
BLOB_RE = re.compile(r"^https?://github\.com/([^/]+)/([^/]+)/(?:blob|raw)/([^/]+)/(.+)$")
REL_RE = re.compile(r"^https?://github\.com/([^/]+)/([^/]+)/releases/download/([^/]+)/(.+)$")
REPO_RE = re.compile(r"^https?://github\.com/([^/]+)/([^/]+)/?$")


def cmd_get(a):
    url = a.url
    m = RAW_RE.match(url)
    if m:
        return cmd_file(argparse.Namespace(repo=m.group(1) + "/" + m.group(2), path=m.group(4), ref=m.group(3), out=a.out))
    m = BLOB_RE.match(url)
    if m:
        return cmd_file(argparse.Namespace(repo=m.group(1) + "/" + m.group(2), path=m.group(4), ref=m.group(3), out=a.out))
    m = REL_RE.match(url)
    if m:
        try:
            data, status, hdrs = req(url, timeout=300)
        except urllib.error.HTTPError as e:
            return die("HTTP %d %s" % (e.code, e.reason), 1)
        if a.out:
            with open(a.out, "wb") as f:
                f.write(data)
            print("%s (%d bytes)" % (a.out, len(data)))
        else:
            sys.stdout.buffer.write(data)
        return 0
    m = REPO_RE.match(url)
    if m:
        return cmd_repo(argparse.Namespace(repo=m.group(1) + "/" + m.group(2), ref=a.ref or "HEAD", out=a.out or "."))
    return die("unsupported URL: " + url, 2)


def main():
    p = argparse.ArgumentParser(description="GitHub official-channel fetcher")
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("file")
    f.add_argument("repo")
    f.add_argument("path")
    f.add_argument("--ref")
    f.add_argument("--out")
    f.set_defaults(fn=cmd_file)
    r = sub.add_parser("repo")
    r.add_argument("repo")
    r.add_argument("--ref", default="master")
    r.add_argument("--out", required=True)
    r.set_defaults(fn=cmd_repo)
    g = sub.add_parser("get")
    g.add_argument("url")
    g.add_argument("--out")
    g.add_argument("--ref")
    g.set_defaults(fn=cmd_get)
    sub.add_parser("probe").set_defaults(fn=lambda a: probe())
    a = p.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    import urllib.parse  # noqa: E402  (used by api_file)
    sys.exit(main())
