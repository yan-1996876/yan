"""Probe: can we render JS pages and click with a real Chrome?

Usage: web_probe.py <url>
Prints title, visible text length, first lines, then clicks the first nav link
that changes the URL and reports where it landed + screenshot path.
"""
import sys, pathlib
from playwright.sync_api import sync_playwright

url = sys.argv[1] if len(sys.argv) > 1 else "https://dshpluginhub.ai/zh/plugins/suqingsq-dsh-session-tools"
out = pathlib.Path(r"C:/Users/Administrator/.dsh/tmp/web_probe.png")
out.parent.mkdir(parents=True, exist_ok=True)

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.goto(url, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_timeout(3500)

    title = pg.title()
    text = pg.inner_text("body")
    print(f"TITLE: {title}")
    print(f"TEXT_LEN: {len(text)}")
    print("HEAD: " + " / ".join([l.strip() for l in text.splitlines() if l.strip()][:8]))

    before = pg.url
    links = pg.locator("a[href]")
    landed = None
    for i in range(min(links.count(), 12)):
        a = links.nth(i)
        try:
            href = a.get_attribute("href") or ""
            if not href or href.startswith("#") or href.startswith("javascript"):
                continue
            a.click(timeout=5000)
            pg.wait_for_load_state("load", timeout=15000)
            pg.wait_for_timeout(500)
            if pg.url != before:
                landed = (pg.url, pg.title(), len(pg.inner_text("body")))
                break
        except Exception:
            continue
    if landed:
        print(f"CLICK_OK: {landed[0]} | {landed[1]} | text={landed[2]}")
    else:
        print("CLICK_OK: none-navigated")

    pg.go_back(wait_until="load")
    pg.screenshot(path=str(out), full_page=False)
    print(f"SHOT: {out} ({out.stat().st_size} bytes)")
    b.close()
