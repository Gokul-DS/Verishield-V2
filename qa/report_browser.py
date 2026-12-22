"""Render sample reports locally. Optional screenshots stay in the designated QA folder."""
from io import BytesIO
import os
from pathlib import Path

from playwright.sync_api import expect
from pypdf import PdfReader

from review_browser import run


def exercise(browser, base):
    folder = os.getenv("VERISHIELD_QA_OUTPUT")
    if folder:
        Path(folder).mkdir(parents=True, exist_ok=True)

    def save(name, data):
        if folder:
            (Path(folder) / name).write_bytes(data)

    page = browser.new_page(viewport={"width": 1366, "height": 840})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())
    page.set_default_timeout(8000)
    page.goto(base + "/login")
    page.fill("#username", "admin")
    page.fill("#password", os.environ["LIVE_ADMIN_PASSWORD"])
    page.click("button[type=submit]")
    page.wait_for_url("**/dashboard")
    page.goto(base + "/result/1")
    page.select_option("#review_status", "Reviewed")
    page.fill("#reviewer_notes", "Checked expiry against the original.\nFollow up before relying on this scan.")
    page.locator("#review-decision button").first.click()
    expect(page.locator(".alert").first).to_contain_text("Review saved")
    for mode in ("detail", "summary"):
        page.goto(base + "/report/1?mode=" + mode)
        for width in [320, 390, 640, 768, 1024, 1366]:
            page.set_viewport_size({"width": width, "height": 840})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (mode, width)
        with page.expect_download() as download:
            page.get_by_text("Download PDF", exact=True).click()
        server = Path(download.value.path()).read_bytes()
        printed = page.pdf(format="A4", print_background=True)
        for origin, data in [("server", server), ("browser", printed)]:
            save(f"{mode}-{origin}.pdf", data)
            pdf = PdfReader(BytesIO(data))
            text = " ".join(p.extract_text() for p in pdf.pages)
            assert "Reviewed" in text and "UNRATED" in text
            assert ("Practice Applicant" in text) == (mode == "detail")
            assert ("Follow up" in text) == (mode == "detail")
            assert "PRACTICE-01" not in text
            print(mode, origin, len(pdf.pages), "pages")
        page.get_by_text("← Back to result", exact=True).click()
        page.wait_for_url("**/result/1")
    notes = "தேதி சரிபார்க்கவும்"
    page.fill("#reviewer_notes", notes)
    page.locator("#review-decision button").first.click()
    page.goto(base + "/report/1/download")
    expect(page.locator(".notes")).to_have_text(notes)
    expect(page.locator(".notice")).to_have_count(1)
    expect(page.locator(".tools .primary")).to_have_count(0)
    print_data = page.pdf(format="A4", print_background=True)
    assert len(PdfReader(BytesIO(print_data)).pages) >= 1
    save("unicode-browser.pdf", print_data)
    assert not errors, errors
    print("PASS browser report links, masked content, mobile widths, print and font fallback")


if __name__ == "__main__":
    run(exercise)
