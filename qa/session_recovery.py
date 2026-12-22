"""A transient failure must hide the page without losing a still-valid local review."""
import os

from playwright.sync_api import expect

from review_browser import run


def exercise(browser, base):
    page = browser.new_context(viewport={"width": 390, "height": 820}).new_page()
    page.set_default_timeout(18000)
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())
    page.goto(base + "/login")
    page.fill("#username", "admin")
    page.fill("#password", os.environ["LIVE_ADMIN_PASSWORD"])
    page.click("button[type=submit]")
    page.wait_for_url("**/dashboard")
    with page.expect_response(base + "/session/state"):
        page.goto(base + "/result/1")
    page.fill("#reviewer_notes", "In progress")
    page.route("**/session/state", lambda r: r.fulfill(status=503, body="Busy"), times=1)
    page.locator(".session-paused").wait_for(state="attached")
    expect(page.locator("main")).to_be_hidden()
    expect(page.locator("#idle-continue")).to_have_text("Check connection")
    page.locator("#idle-continue").click()
    expect(page.locator("#idle-continue")).to_have_text("Continue session")
    page.locator("#idle-continue").click()
    expect(page.locator("#idle-warning")).to_be_hidden()
    expect(page.locator("#reviewer_notes")).to_have_value("In progress")
    print("PASS temporary failure hid content and retry restored unsaved notes", flush=True)

    # A failure followed by real revocation must not reveal the draft.
    page.route("**/session/state", lambda r: r.abort(), times=1)
    page.locator(".session-paused").wait_for(state="attached")
    second = page.context.new_page()
    second.set_viewport_size({"width": 1280, "height": 820})
    second.goto(base + "/dashboard")
    second.locator('#navigation form[action="/logout"] button').click()
    second.wait_for_url("**/login")
    page.locator("#idle-continue").click()
    expect(page.locator(".session-ended")).to_be_visible()
    expect(page.locator("#reviewer_notes")).to_have_count(0)
    assert "Practice Applicant" not in page.content()
    print("PASS retry after sign-out discarded stale view", flush=True)


if __name__ == "__main__":
    run(exercise, idle_seconds=20)
