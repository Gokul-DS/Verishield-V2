"""Optional browser audit with a local axe-core script and disposable fixtures."""
import json
import os
from pathlib import Path

from review_browser import run

PAGES = (
    "/login", "/dashboard", "/review-queue", "/history", "/history/delete/1", "/audit", "/team",
    "/result/1", "/report/1", "/report/1?mode=summary", "/settings", "/screening", "/limitations", "/about",
)


def scan(browser, base):
    source = Path(os.environ["AXE_CORE_PATH"]).read_text(encoding="utf-8")
    findings = []
    for width in (390, 1366):
        page = browser.new_page(viewport={"width": width, "height": 850}, reduced_motion="reduce")
        page.set_default_timeout(10000)
        page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())
        for path in PAGES:
            response = page.goto(base + path)
            assert response.status == 200 and page.url == base + path
            page.add_script_tag(content=source)
            report = page.evaluate("""async () => {
                const results = await axe.run(document, {
                  runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa']},
                  resultTypes: ['violations']
                });
                return results.violations.map(v => ({
                    rule:v.id, impact:v.impact,
                    nodes:v.nodes.map(n => ({target:n.target, summary:n.failureSummary}))
                }));
            }""")
            findings.append(dict(width=width, path=path, violations=report))
            if path == "/login":
                page.fill("#username", "admin")
                page.fill("#password", os.environ["LIVE_ADMIN_PASSWORD"])
                page.click("button[type=submit]")
                page.wait_for_url("**/dashboard")
        page.context.close()
    print(json.dumps(findings, indent=2))
    if any(check["violations"] for check in findings):
        raise SystemExit(1)


if __name__ == "__main__":
    run(scan)
