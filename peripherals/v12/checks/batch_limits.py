"""Exercise the file limit, the maximum number of cases and cancellation from the UI."""

from pathlib import Path
import json
import argparse
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from durable_smoke import session


def check(page):
    def act(key):
        page.locator(f'[data-do="{key}"]').first.click()

    def submit(data):
        page.locator("#batchFile").set_input_files(
            {
                "name": "test.json",
                "mimeType": "application/json",
                "buffer": json.dumps(data, ensure_ascii=False).encode(),
            }
        )
        page.locator("#batchForm [type=submit]").click()

    page.locator("[data-go=batch]").click()
    act("vault-create")
    page.select_option("#inputSet", "file")
    cases = [
        {"turns": ["日常合成对话。" * 32, "没有感到焦虑。", "另一个合成片段。" * 32], "by": 0}
        for _ in range(500)
    ]
    submit(cases + cases[:1])
    assert "500" in page.inner_text(".warning")
    submit(cases)
    page.locator("#taskProgress [data-do=close]").click()
    page.wait_for_timeout(250)
    assert page.evaluate("archiveDB.list('batch',0)") == []
    act("vault-create")
    page.select_option("#inputSet", "file")
    submit(cases)
    page.wait_for_selector("tbody tr:nth-child(500)", state="attached", timeout=30000)
    assert page.inner_text(".stat:first-child strong") == "500"
    assert len(page.evaluate("archiveDB.list('batch',0)")) == 1
    print(
        "PASS 500 cases, 1500 turns, 501 rejected, cancellation generated no record; one record after completion."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--chromium", default=None)
    p.add_argument("--loop")
    p.add_argument("--mono", default="mono")
    args = p.parse_args()
    with sync_playwright() as pw, TemporaryDirectory() as d:
        with session(pw, Path(d), 1440, args) as page:
            check(page)
