"""Run from the repository root. Uses local Chromium and synthetic data only."""
import logging
import os
import secrets
import sys
import tempfile
import threading
from datetime import timedelta
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import vault


def seed():
    from clock_utc import utc_now
    from database import db
    from models.document import Document
    from models.screening import Screening
    from services.private_files import Asset

    name = "example.png"
    doc = Document(document_type="Passport", original_filename=name,
                   stored_filename=name, file_hash="b" * 64)
    db.session.add(Asset(name=name, data=Path("samples/expired.png").read_bytes()))
    db.session.add(doc)
    db.session.flush()
    for i in range(16):
        db.session.add(Screening(
            document_id=doc.id, full_name="Practice Applicant", document_type="Passport",
            document_number="PRACTICE-01", recommendation="Check the sample manually.",
            status="Requires Manual Verification" if i % 2 else "Pending Review",
            risk_level="UNRATED", created_at=utc_now()-timedelta(hours=32-i),
        ))
    db.session.commit()
    vault.checkpoint(vault.active)


def exercise(browser, base):
    errors = []

    def login(name, password, width):
        page = browser.new_page(viewport={"width": width, "height": 860})
        page.set_default_timeout(6000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("response", lambda r: errors.append((r.url, r.status)) if r.status >= 400 else None)
        page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())
        page.goto(base + "/login")
        page.fill("#username", name)
        page.fill("#password", password)
        page.click("button[type=submit]")
        page.wait_for_url("**/dashboard")
        return page

    def check_width(page):
        extra = page.evaluate("document.documentElement.scrollWidth - innerWidth")
        assert extra <= 1, (page.url, page.viewport_size, extra)

    admin = login("admin", os.environ["LIVE_ADMIN_PASSWORD"], 1366)
    admin.goto(base + "/team")
    password = secrets.token_urlsafe(22)
    admin.fill("[name=name]", "reviewer")
    admin.fill("[name=password]", password)
    admin.locator("form:has([name=name]) select").select_option("reviewer")
    admin.get_by_text("Add member", exact=True).click()
    expect(admin.locator("strong", has_text="reviewer").first).to_be_visible()
    member = login("reviewer", password, 390)
    menu = member.locator("#menu")
    menu.focus()
    member.keyboard.press("Enter")
    expect(menu).to_have_attribute("aria-expanded", "true")
    member.keyboard.press("Escape")
    expect(menu).to_have_attribute("aria-expanded", "false")
    expect(menu).to_be_focused()
    member.keyboard.press("Enter")
    member.locator('#navigation a[href="/review-queue"]').click()
    member.wait_for_url("**/review-queue")
    for width in [320, 360, 390, 768, 992, 1024, 1366]:
        member.set_viewport_size({"width": width, "height": 820})
        check_width(member)
        first = member.locator(".case").first.bounding_box()
        assert first and first["y"] + first["height"] <= 820, (width, first)
    member.set_viewport_size({"width": 390, "height": 820})
    expect(member.locator(".case")).to_have_count(12)
    member.get_by_text("Next", exact=True).focus()
    member.keyboard.press("Enter")
    expect(member.locator(".case")).to_have_count(4)
    member.get_by_text("Previous", exact=True).focus()
    member.keyboard.press("Enter")
    member.locator(".case").first.click()
    member.wait_for_url("**/result/1?**")
    check_width(member)
    admin.goto(base + "/result/1")
    member.fill("#reviewer_notes", "Unsaved")
    member.once("dialog", lambda dialog: dialog.dismiss())
    member.get_by_role("button", name="Claim case").click()
    expect(member.locator("#reviewer_notes")).to_have_value("Unsaved")
    member.fill("#reviewer_notes", "")
    member.get_by_role("button", name="Claim case").click()
    expect(member.locator(".owner-card")).to_contain_text("Claimed by you")
    admin.select_option("#review_status", "Reviewed")
    admin.locator('button:has-text("Save Review Determination")').click()
    expect(admin.locator(".alert").first).to_contain_text("This case changed")
    expect(admin.locator("#review_status")).to_have_count(0)
    member.goto(base + "/review-queue")
    member.get_by_text("My cases", exact=True).click()
    expect(member.locator(".case")).to_have_count(1)
    member.locator(".case").first.click()
    member.fill("#reviewer_notes", "Synthetic review")
    member.select_option("#review_status", "Reviewed")
    member.locator('button:has-text("Save Review Determination")').click()
    expect(member.locator(".review-trail")).to_contain_text("Pending Review → Reviewed")
    expect(member.locator(".owner-card")).to_have_count(0)
    member.locator(".review-trail a").click()
    member.get_by_text("My cases", exact=True).click()
    expect(member.locator(".case")).to_have_count(0)
    member.goto(base + "/review-queue?owner=free&view=manual&sort=newest")
    member.locator(".case").first.click()
    expect(member.locator(".page-heading")).to_contain_text("#000016")
    member.select_option("#review_status", "Reviewed")
    member.get_by_role("button", name="Save and open next").focus()
    member.keyboard.press("Enter")
    expect(member.locator(".page-heading")).to_contain_text("#000014")
    expect(member.locator(".alert").first).to_contain_text("#000016")
    member.get_by_text("← Back to queue", exact=True).click()
    expect(member.locator('.owner-tabs [aria-current]')).to_have_text("Unassigned")
    expect(member.locator('.queue-tabs [aria-current]')).to_contain_text("Manual verification")
    expect(member.locator(".case").first).to_contain_text("#000014")
    admin.goto(base + "/team")
    admin.set_viewport_size({"width": 320, "height": 800})
    check_width(admin)
    admin.get_by_text("Browse unassigned", exact=True).click()
    admin.locator(".case").first.click()
    expect(admin.locator(".page-heading")).to_contain_text("#000002")
    check_width(admin)
    admin.select_option("#assigned-reviewer", label="reviewer")
    admin.get_by_role("button", name="Assign case").click()
    expect(admin.locator(".owner-card")).to_contain_text("Claimed by reviewer")
    member.goto(base + "/review-queue?owner=mine")
    expect(member.locator(".case")).to_have_count(1)
    expect(member.locator(".case").first).to_contain_text("#000002")
    admin.goto(base + "/team")
    row = admin.locator(".workload tr", has_text="reviewer")
    expect(row.locator("td").nth(0)).to_have_text("1")
    expect(row.locator("td").nth(1)).to_have_text("1")
    expect(row.locator("td").nth(2)).to_have_text("1")
    admin.goto(base + "/result/2")
    admin.get_by_role("button", name="Release as admin").click()
    expect(admin.locator(".owner-card")).to_contain_text("Unassigned")
    member.reload()
    expect(member.locator(".case")).to_have_count(0)
    admin.get_by_text("Case events", exact=True).click()
    expect(admin.locator("#case_id")).to_have_value("2")
    expect(admin.locator("tbody")).to_contain_text("Review assigned")
    admin.select_option("#action", "Review assigned")
    admin.get_by_role("button", name="Filter", exact=True).click()
    expect(admin.locator("tbody tr")).to_have_count(1)
    assert admin.url == base + "/audit"
    for path in ("/history", "/audit"):
        admin.goto(base + path)
        for width in (320, 390, 540, 768, 1024, 1366):
            admin.set_viewport_size({"width": width, "height": 820})
            check_width(admin)
    admin.goto(base + "/history")
    admin.fill("#search", "Practice Applicant")
    admin.locator("#search").press("Enter")
    expect(admin.locator("tbody tr")).to_have_count(12)
    admin.locator(".browse-pages button", has_text="Next").click()
    expect(admin.locator("tbody tr")).to_have_count(4)
    expect(admin.locator("#search")).to_have_value("Practice Applicant")
    assert admin.url == base + "/history"
    admin.fill("#search", "#000001")
    admin.get_by_role("button", name="Filter", exact=True).click()
    expect(admin.locator("tbody tr")).to_have_count(1)
    expect(admin.locator("tbody")).to_contain_text("#000001")
    admin.get_by_role("link", name="Delete case 1 after preview").click()
    expect(admin.locator(".removal")).to_contain_text("Shared with 15 other cases")
    admin.get_by_text("Cancel", exact=True).click()
    admin.wait_for_url("**/history")
    admin.goto(base + "/history/delete/1")
    admin.fill("#confirm", "000001")
    admin.get_by_role("button", name="Delete case #000001").click()
    admin.wait_for_url("**/history")
    expect(admin.locator(".alert").first).to_contain_text("deleted successfully")
    admin.goto(base + "/result/2")
    expect(admin.locator(".viewer-doc-image").first).to_be_attached()
    assert not errors, errors
    print("PASS two signed-in users, seven widths, pagination, claim, stale tab, decision, release, filtered next and back, admin assignment, workload, history, audit and removal")


def run(scenario=exercise, *, idle_seconds=None):
    with tempfile.TemporaryDirectory() as tmp, vault.profile(
        Path(tmp) / "profiles", "admin", secrets.token_urlsafe(20), True
    ):
        os.environ.update(
            LIVE_DATABASE_URL="sqlite:///:memory:", DEMO_MODE="false",
            LIVE_ADMIN_PASSWORD=secrets.token_urlsafe(20),
            DEFAULT_ADMIN_USER="admin", VERISHIELD_DATA_DIR=tmp,
        )
        from app import app
        if idle_seconds is not None:
            # Test instance only. Never change the application default.
            app.config["IDLE_SECONDS"] = idle_seconds
        with app.app_context():
            seed()
        logging.getLogger("werkzeug").setLevel(logging.ERROR)
        server = make_server("127.0.0.1", 0, app, threaded=False)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
                try:
                    scenario(browser, f"http://127.0.0.1:{server.server_port}")
                finally:
                    browser.close()
        finally:
            server.shutdown()
            thread.join()
            server.server_close()


if __name__ == "__main__":
    run()
