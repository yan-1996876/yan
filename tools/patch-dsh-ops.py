#!/usr/bin/env python
"""Re-apply the dsh-ops version-gate patch after a reinstall.

dsh-ops 0.4.4 declares engines.dsh ">=0.2.0-rc.2 <0.2.2-0", so the 0.2.2
loader refuses to load it. The plugin itself imports cleanly and its tools
work on 0.2.2, so we widen the gate to <0.2.3-0.

  python patch-dsh-ops.py          # patch if needed (idempotent)
  python patch-dsh-ops.py --check  # print "ok" / "drift", exit 1 on drift
"""

import datetime
import json
import pathlib
import shutil
import sys

PKG = pathlib.Path(
    r"C:/Users/Administrator/.dsh/profiles/desktop/node_modules/dsh-ops/package.json"
)
OLD = ">=0.2.0-rc.2 <0.2.2-0"
NEW = ">=0.2.0-rc.2 <0.2.3-0"


def is_patched(data):
    peer = data.get("peerDependencies", {}).get("@deepseek-ai/dsh")
    return data.get("engines", {}).get("dsh") == NEW and peer == NEW


def main():
    check = "--check" in sys.argv
    if not PKG.exists():
        print("missing dsh-ops package: %s" % PKG)
        return 2

    data = json.loads(PKG.read_text(encoding="utf-8"))
    if check:
        ok = is_patched(data)
        print("ok" if ok else "drift")
        return 0 if ok else 1

    if is_patched(data):
        print("already patched")
        return 0

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    shutil.copy2(PKG, PKG.with_name("package.json.bak-ops-" + stamp))

    text = PKG.read_text(encoding="utf-8")
    text = text.replace('"dsh": "%s"' % OLD, '"dsh": "%s"' % NEW)
    text = text.replace('"@deepseek-ai/dsh": "%s"' % OLD, '"@deepseek-ai/dsh": "%s"' % NEW)
    PKG.write_text(text, encoding="utf-8")

    data = json.loads(PKG.read_text(encoding="utf-8"))
    if not is_patched(data):
        print("patch did not stick")
        return 3
    print("patched")
    return 0


if __name__ == "__main__":
    sys.exit(main())
