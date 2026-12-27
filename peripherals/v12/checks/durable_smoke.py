"""Reload and restart storage through real IndexedDB or a portable C# SQLite test host."""

from pathlib import Path
from contextlib import contextmanager
from tempfile import TemporaryDirectory
import argparse, json, subprocess
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
URL = "https://safetriage.invalid/app.html"
ERRORS = []


@contextmanager
def session(pw, path, width, args):
    proc = None
    ctx = pw.chromium.launch_persistent_context(
        str(path / "profile"),
        executable_path=args.chromium,
        headless=True,
        accept_downloads=True,
        viewport=dict(width=width, height=900),
    )
    p = ctx.pages[0]
    p.set_default_timeout(8000)
    p.on("pageerror", lambda e: ERRORS.append(str(e)))
    p.on("dialog", lambda d: d.accept())
    p.on(
        "request",
        lambda q: ERRORS.append(q.url) if q.url.startswith("http") and q.url != URL else None,
    )
    if args.loop:
        proc = subprocess.Popen(
            [args.mono, args.loop, str(path / "test.sqlite")],
            text=True,
            encoding="utf8",
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )

        def send(obj):
            proc.stdin.write(json.dumps(obj, ensure_ascii=False) + "\n")
            proc.stdin.flush()
            return json.loads(proc.stdout.readline())

        p.expose_function("sendToSQLite", send)
        p.add_init_script("""let sink;window.chrome=window.chrome||{};
        window.chrome.webview={addEventListener:(_,fn)=>sink=fn,postMessage:async data=>{
        if(typeof data==="string"){window.testStatus=data;return;}
        sink({data:await window.sendToSQLite(data)});}}""")
        p.route(
            URL,
            lambda route: route.fulfill(
                path=str(ROOT / "SafeTriage.html"), content_type="text/html; charset=utf-8"
            ),
        )
        p.goto(URL)
        p.evaluate("desktopSelfTest()")
        assert p.evaluate("window.testStatus") == "check-ok"
    else:
        p.goto((ROOT / "SafeTriage.html").as_uri())
    p.wait_for_selector("#tl")
    try:
        yield p
    finally:
        ctx.close()
        if proc:
            proc.stdin.close()
            assert proc.wait(timeout=5) == 0
    assert not ERRORS, ERRORS


def run(pw, d, width, args):
    def fits(label):
        assert p.evaluate("document.body.scrollWidth<=innerWidth"), (width, label)
        if args.screens:
            p.screenshot(path=str(args.screens / f"{width}-{label}.png"))

    def nav(page):
        if width <= 940:
            p.locator(".hamburger").click()
        p.locator(f'[data-go="{page}"]').click()

    def act(key):
        p.locator(f'[data-do="{key}"]').first.click()

    def submit(form):
        p.locator(f"#{form} [type=submit]").click()

    def download(key):
        with p.expect_download() as dl:
            act(key)
        return dl.value.path().read_text(encoding="utf-8-sig")

    def upload(selector, data):
        p.locator(selector).set_input_files(
            {
                "name": "items.json",
                "mimeType": "application/json",
                "buffer": json.dumps(data).encode(),
            }
        )

    def count(selector, n):
        expect(p.locator(selector)).to_have_count(n, timeout=10000)

    with session(pw, d, width, args) as p:
        fits("overview")
        act("new")
        p.fill("#caseName", "恢复用例与 <b>标签</b>")
        p.fill("#lines", "邮箱 test@sample.invalid\n号码 １３８０\n０１１２２３３")
        submit("editor")
        act("review")
        p.fill("#note", "备注 CANARY-SECRET42")
        act("saveReview")
        nav("history")
        act("vault-save")
        p.fill("#versionName", "本机记录 <b>一</b>")
        submit("historyForm")
        count(".savedrow", 1)
        fits("history")
        assert p.locator(".recinfo b b").count() == 0
        snapshot = json.loads(
            download(p.locator("[data-do^='vault-download:']").first.get_attribute("data-do"))
        )
        redacted = json.dumps(snapshot, ensure_ascii=False)
        assert all(x not in redacted for x in ["sample.invalid", "１３８０", "0112233", "SECRET42"])
        nav("batch")
        act("vault-preset")
        submit("batchForm")
        count("tbody tr", 64)
        fits("batch")
        assert "62" == p.inner_text(".stat:first-child strong")
        act("vault-filter:diff")
        count("tbody tr", 2)
        assert p.locator(".joblink").all_text_contents() == ["M01", "M08"]
        act("vault-row:0")
        count(".caserow", 2)
        act("close")
        assert len(download("vault-csv").splitlines()) == 65
        assert len(json.loads(download("vault-jobjson"))["cases"]) == 64
        act("vault-back")
        count(".savedrow", 1)
        act("vault-create")
        p.select_option("#inputSet", "file")
        upload("#batchFile", [dict(turns=["no problem"], by=2)])
        submit("batchForm")
        p.wait_for_selector(".warning")
        upload(
            "#batchFile",
            [
                dict(turns=["邮箱 lab@sample.invalid", "CODE42"], canaries=["CODE42"]),
                dict(turns=["核对"], by=0),
            ],
        )
        submit("batchForm")
        count("tbody tr", 2)
        raw = download("vault-jobjson")
        assert "CODE42" not in raw and "lab@" not in raw
        assert "未标注 1" in p.inner_text(".callout")
        act("vault-back")
        count(".savedrow", 2)
        fits("list")
    with session(pw, d, width, args) as p:
        nav("history")
        count(".savedrow", 1)
        p.locator("[data-do^='vault-view:']").first.click()
        p.wait_for_selector("#tl")
        assert "LOCAL-001" in p.inner_text(".meta") and "已复核" in p.inner_text(".meta")
        assert "sample.invalid" not in p.inner_text("#tl") and "已隐藏" in p.inner_text("#tl")
        nav("batch")
        count(".savedrow", 2)
        p.locator("[data-do^='vault-view:']").first.click()
        count("tbody tr", 2)
        act("vault-rerun")
        submit("batchForm")
        p.wait_for_selector("dialog", state="hidden")
        p.locator("h1").filter(has_text="复跑").wait_for()
        act("vault-back")
        count(".savedrow", 3)
        p.locator("[data-do^='vault-delete:']").first.click()
        count(".savedrow", 2)
        act("vault-create")
        p.select_option("#inputSet", "contrast")
        submit("batchForm")
        count("tbody tr", 24)
        assert "成对正确 6 / 12" in p.inner_text(".callout")
        act("vault-row:1")
        act("vault-copy:1")
        assert "P01-B" in p.inner_text(".switcher")
        nav("history")
        count(".savedrow", 1)
        p.locator("[data-do^='vault-delete:']").first.click()
        p.wait_for_selector("#archiveRows .empty")
        v1 = {**snapshot, "version": "1.1.0", "cfg": {"retention": 0.75, "threshold": 0.62}}
        upload("#file", v1)
        p.wait_for_selector("#tl")
        assert p.evaluate("cfg.mode") == "rules"
        p.evaluate(
            """async()=>{for(let i=0;i<29;i++)await archiveDB.add("history",{title:"test",mode:"rules",time:1,count:1,notes:0},{})}"""
        )
        nav("history")
        count(".savedrow", 25)
        p.locator("[data-do^='vault-next:']").click()
        count(".savedrow", 4)
        act("vault-prev")
        count(".savedrow", 25)
    print(
        width,
        "OK",
        "simulated WebView2 transport with real C# SQLite" if args.loop else "IndexedDB",
        "restart, history, restore, V1.1 migration, pagination, masking, batch, CSV, JSON, filters, labels, rerun, deletion, no external requests",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--chromium", default=None)
    parser.add_argument("--screens", type=Path)
    parser.add_argument("--loop")
    parser.add_argument("--mono", default="mono")
    args = parser.parse_args()
    with sync_playwright() as pw:
        for width in [1440, 390]:
            with TemporaryDirectory() as d:
                run(pw, Path(d), width, args)
