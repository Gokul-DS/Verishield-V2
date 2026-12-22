"""Verify a real browser warning, manual extension and expired reports in a test profile."""
import os
from time import monotonic

from playwright.sync_api import expect

from review_browser import run


def exercise(browser, base):
    errors = []

    def open_case(path):
        page = browser.new_context(viewport={"width": 390, "height": 820}).new_page()
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())
        page.goto(base + "/login")
        page.fill("#username", "admin")
        page.fill("#password", os.environ["LIVE_ADMIN_PASSWORD"])
        page.click("button[type=submit]")
        page.wait_for_url("**/dashboard")
        page.goto(base + path)
        return page

    idle = open_case("/report/1")
    working = open_case("/result/2")
    started = monotonic()
    working.fill("#reviewer_notes", "Practice draft still in form")
    expect(idle.locator("main")).to_contain_text("Practice Applicant")
    working.locator("#idle-warning").wait_for(state="visible", timeout=80000)
    expect(working.locator("#idle-continue")).to_be_focused()
    expect(idle.locator("#idle-warning")).to_be_visible()
    working.keyboard.press("Enter")
    expect(working.locator("#idle-warning")).to_be_hidden()
    expect(working.locator("#reviewer_notes")).to_have_value("Practice draft still in form")
    print(f"PASS explicit extension kept unsaved review at {monotonic()-started:.1f}s", flush=True)
    idle.locator(".session-ended").wait_for(state="visible", timeout=85000)
    assert "Practice Applicant" not in idle.content()
    assert "#000001" not in idle.content()
    assert idle.request.get(base + "/api/history").status == 401
    print(f"PASS inactive report removed at {monotonic()-started:.1f}s", flush=True)
    working.locator("#idle-continue").click(timeout=12000)
    expect(working.locator("#idle-warning")).to_be_hidden()
    assert working.request.get(base + "/api/history").status == 200
    second = working.context.new_page()
    second.set_viewport_size({"width": 1280, "height": 850})
    second.goto(base + "/dashboard")
    second.locator("#navigation").locator('form[action="/logout"] button').click()
    second.wait_for_url("**/login")
    working.locator(".session-ended").wait_for(state="visible", timeout=40000)
    assert "Practice draft still in form" not in working.content()
    assert not errors, errors
    print("PASS sign-out in another tab hid the old view", flush=True)


if __name__ == "__main__":
    run(exercise, idle_seconds=120)
