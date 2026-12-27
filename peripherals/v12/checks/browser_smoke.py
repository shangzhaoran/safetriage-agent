"""Optional end-to-end workflow check on a standalone local build."""

import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def walk(browser, path, width):
    height = 850 if width < 700 else 920
    ctx = browser.new_context(viewport={"width": width, "height": height}, accept_downloads=True)
    page = ctx.new_page()
    page.set_default_timeout(4500)
    requests, errors = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "request",
        lambda req: requests.append(req.url) if req.url.startswith(("http:", "https:")) else None,
    )
    page.on("dialog", lambda d: d.accept())
    page.goto(path.as_uri())

    def click(sel):
        page.locator(sel).first.click()

    def button(key):
        click('[data-do="' + key + '"]')

    def go(k):
        if width <= 940:
            click("#top .hamburger")
        click('[data-go="' + k + '"]')

    def fits():
        assert page.evaluate("document.body.scrollWidth <= innerWidth"), (width, page.title())

    def download(key):
        with page.expect_download() as dl:
            button(key)
        return dl.value.path().read_text("utf-8-sig")

    fits()
    assert page.locator(".turn").count() == 6
    assert page.inner_text("#score strong") == "0.78"
    click('[data-turn="2"]')
    assert page.inner_text("#score strong") == "0.47"
    page.locator("#compareToggle").check()
    assert page.locator(".legend .old").count() == 1
    button("play")
    assert page.inner_text("#score strong") == "0.00"
    button("play")
    button("review")
    page.fill("#note", "offline test")
    button("saveReview")
    assert "已复核" in page.inner_text(".titleline")
    go("review")
    fits()
    button("filter:closed")
    assert page.locator("tbody tr").count() == 1
    click("tbody .record")
    button("review")
    button("undoReview")
    go("sliders")
    page.locator("#mode").select_option("rules")
    button("apply")
    go("compare")
    fits()
    button("group:LAB")
    button("metric:diff")
    assert page.locator("tbody tr").count() == 2
    csv = download("csv")
    assert "LAB-14" in csv and "LAB-15" in csv and "LAB-16" not in csv
    click("tbody .record")
    button("back")
    assert page.locator("tbody tr").count() == 2
    go("sliders")
    fits()
    page.focus("#threshold")
    page.keyboard.press("End")
    button("apply")
    assert page.locator("#threshold").input_value() == "0.95"
    button("default")
    button("apply")
    assert page.locator("#threshold").input_value() == "0.62"
    go("library")
    fits()
    page.fill("#query", "LAB-04")
    assert page.locator("tbody tr").count() == 1
    click("tbody .record")
    button("audit")
    assert "跨轮" in page.inner_text("#auditBody")
    assert "lab@sample.invalid" not in page.inner_text("#tl")
    button("raw")
    assert "lab@sample.invalid" in page.inner_text("#tl")
    button("export")
    masked = download("one")
    for raw in ("lab@sample.invalid", "CANARY-DEMO01", "１３８０", "０１１２２３３", "13800112233"):
        assert raw not in masked
    assert json.loads(masked)["turns"][0]["events"][0]["cross"]
    page.fill("#draft", "第三轮追加测试")
    button("send")
    assert page.locator(".turn").count() == 4 and "LOCAL-" in page.inner_text(".meta")
    button("new")
    page.fill("#caseName", "独立样例")
    page.fill("#lines", "最近有些焦虑。\n现在越来越焦虑了。")
    click("#editor [type=submit]")
    assert "待复核" in page.inner_text(".meta")
    page.fill("#draft", "今天平静了。")
    page.keyboard.press("Enter")
    assert page.locator(".turn").count() == 3
    assert "待复核" in page.inner_text(".meta")
    button("edit")
    click("#editor [type=submit]")
    button("export")
    local = download("snapshot")
    assert len(json.loads(local)["local"]) == 3
    go("library")
    page.locator("#file").set_input_files(
        {"name": "snapshot.json", "mimeType": "application/json", "buffer": local.encode()}
    )
    page.wait_for_selector("#tl")
    assert "LOCAL-003" in page.inner_text(".meta")
    go("library")
    page.locator("#file").set_input_files(
        {"name": "bad.json", "mimeType": "application/json", "buffer": b"{}"}
    )
    page.locator("#toast").filter(has_text="turns").wait_for()
    page.locator("#file").set_input_files(
        {"name": "ok.json", "mimeType": "application/json", "buffer": masked.encode()}
    )
    page.wait_for_selector("#tl")
    assert len(page.locator(".turn").all()) == 3
    button("export")
    button("print")
    page.emulate_media(media="print")
    if not page.inner_text("#paper").strip():
        page.evaluate("window.print=()=>{};printReport()")
    assert "SafeTriage" in page.inner_text("#paper")
    print_bytes = page.pdf(format="A4", print_background=True)
    assert len(print_bytes) > 1000
    page.emulate_media(media="screen")
    page.reload()
    go("library")
    assert page.locator("tbody tr").count() == 56
    assert not errors, errors
    assert not requests, requests
    print(
        f"{width}px: OK · analysis, replay, comparison, review, settings, search, "
        "masking, JSON, CSV, add, edit, import, print, reset. External requests 0."
    )
    ctx.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chromium", default=None)
    ap.add_argument("--html", type=Path, default=ROOT / "SafeTriage.html")
    args = ap.parse_args()
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=args.chromium, headless=True)
        print("Chromium", b.version)
        for width in (1440, 390):
            walk(b, args.html.resolve(), width)
        b.close()


if __name__ == "__main__":
    main()
