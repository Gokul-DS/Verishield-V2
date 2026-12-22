import os
import secrets
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, os.getcwd())
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

import vault

with (
    tempfile.TemporaryDirectory() as d,
    vault.profile(Path(d) / "profiles", "admin", secrets.token_urlsafe(20), True),
):
    os.environ["LIVE_DATABASE_URL"] = "sqlite:///:memory:"
    os.environ.update(
        DEMO_MODE="false",
        LIVE_ADMIN_PASSWORD=secrets.token_urlsafe(20),
        VERISHIELD_DATA_DIR=d,
    )
    from app import app

    server = make_server("127.0.0.1", 0, app, threaded=False)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:" + str(server.server_port)
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        page = b.new_page()
        page.set_default_timeout(8000)
        page.on("pageerror", lambda e: print("PAGEERROR", e))
        page.on(
            "console",
            lambda msg: print(msg.text[:180]) if msg.type == "error" else None,
        )
        page.goto(base + "/login")
        page.fill("#username", "admin")
        page.fill("#password", os.environ["LIVE_ADMIN_PASSWORD"])
        page.click("button[type=submit]")
        page.wait_for_url("**/dashboard")
        page.click('a[href="/team"]')
        users = {}
        for role in ["reviewer", "operator"]:
            users[role] = secrets.token_urlsafe(22)
            page.fill("[name=name]", role)
            page.fill("[name=password]", users[role])
            page.locator("form:has([name=name]) select").select_option(role)
            page.get_by_text("Add member", exact=True).click()
            page.wait_for_selector('strong:text-is("' + role + '")')
        page.goto(base + "/screening")
        page.set_input_files(
            "#document_file", str(Path("samples/expired.png").resolve())
        )
        page.click("#screening-form button[type=submit]")
        print(page.url, page.locator("body").inner_text()[:220])
        page.wait_for_url("**/result/1", timeout=30000)
        page.wait_for_selector("#crop")
        page.locator("[data-box]").last.click()
        assert "2020" in page.inner_text("#selection")
        page.check("#weak")
        page.uncheck("#weak")
        page.set_viewport_size({"width": 390, "height": 844})
        for url in ["/team", "/result/1", "/history", "/screening", "/dashboard"]:
            page.goto(base + url)
            print(
                "MOBILE",
                url,
                page.evaluate("document.documentElement.scrollWidth"),
                page.evaluate(
                    'Array.from(document.querySelectorAll("body *")).filter(e=>e.getBoundingClientRect().right>392).slice(0,5).map(e=>e.tagName+"."+e.className)'
                ),
            )
            if url == "/dashboard":
                page.click("#menu")
                page.click('#navigation a[href="/history"]')
                page.wait_for_url("**/history")
        page.set_viewport_size({"width": 1366, "height": 870})
        page.goto(base + "/dashboard")
        page.locator(".case").first.click()
        for role, password in users.items():
            other = b.new_page()
            other.goto(base + "/login")
            other.fill("#username", role)
            other.fill("#password", password)
            other.click("button[type=submit]")
            other.wait_for_url("**/dashboard")
            assert other.request.get(base + "/team").status == 403
            other.locator(".case").first.click()
            other.wait_for_selector("#crop")
            if role == "reviewer":
                other.fill("#reviewer_notes", "Reviewed in separate session")
                other.locator("form:has(#reviewer_notes) button[type=submit]").click()
                assert other.request.get(base + "/report/1/download").status == 200
            else:
                assert other.locator("#reviewer_notes").count() == 0
                assert other.request.get(base + "/report/1/download").status == 403
            other.close()
        page.reload()
        assert page.input_value("#reviewer_notes") == "Reviewed in separate session"
        print("TEAM BROWSER PASS")
        page.fill("#reviewer_notes", "Synthetic inspection")
        page.locator("form:has(#reviewer_notes) button[type=submit]").click()
        page.goto(base + "/report/1")
        assert "2020-01-01" in page.locator("body").inner_text()
        with page.expect_download() as dl:
            page.locator('a[href^="/report/1/download"]').first.click()
        assert dl.value.path().read_bytes().startswith(b"%PDF")
        assert not list(Path(d).rglob("*.pdf"))
        page.goto(base + "/history")
        page.locator('a[href="/history/delete/1"]').click()
        page.fill("#confirm", "000001")
        page.locator(".remove-confirm").click()
        page.wait_for_url("**/history")
        page.wait_for_load_state("networkidle")
        assert not list(Path(d).rglob("*.png")), list(Path(d).rglob("*.png"))
        page.locator('#navigation form[action="/logout"] button').click()
        page.wait_for_url("**/login")
        assert page.request.get(base + "/api/history").status == 401
        print("BROWSER PASS")
        b.close()
    server.shutdown()
