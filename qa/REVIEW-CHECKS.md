# Review workflow checks

Run from the repository root in a disposable environment with synthetic data. Keep personal documents and real profiles outside the checkout. The browser script creates a temporary local profile and two separate signed-in browser sessions. It seeds practice records directly without invoking OCR.

## Reproduce the focused checks

Install the project requirements in a virtual environment, then run the following command.

```sh
python -m pytest -q tests/test_queue.py tests/test_assignments.py tests/test_assignment_profile.py tests/test_review_navigation.py tests/test_queue_matrix.py
```

The optional browser check uses Playwright in a development environment. Set CHROMIUM_PATH to an installed Chromium executable if needed. Playwright is not a runtime dependency of the desktop application.

```sh
python -m pip install playwright
python -m playwright install chromium
python qa/review_browser.py
```

## Evidence from 22 December 2026

- The broader selected run passed 65 tests. It included the focused checks above, API, authentication, duplicate detection, reports, risk, validation, watchlist, session expiry, role permissions, deletion and retention. Pytest emitted one deprecation warning from the installed AnyIO plugin.
- A deterministic fixture covered 480 synthetic rows. It compared the SQL results with independent in-memory filtering across four ownership scopes, four case filters and two sort orders. It checked every page and a forward cursor on each page, including equal timestamps and the exact 24-hour cutoff.
- A temporary profile was created without the assignment table, upgraded, assigned and reopened twice. Its original notes and new ownership survived. This simulates the previous schema and does not exercise every historical installer.
- Forced audit insert failures verified rollback of a claim and rollback of a review together with its automatic release.
- Chromium exercised an administrator and reviewer across separate sessions. The queue fit 320, 360, 390, 768, 992, 1024 and 1366 CSS pixels at 820 pixels high. Checks covered menu focus and Escape, keyboard pagination, dismissing the unsaved-edit warning, stale submissions, filtered navigation, assignment and administrator release. These checks do not constitute an accessibility audit.

Linux test environment included Python 3.12, Flask 3.1.3, Flask-SQLAlchemy 3.1.1, SQLAlchemy 2.1.10, pytest 9.2.0, Playwright 1.62.0 and Chromium 158. Some versions differ from the Windows requirements. The checks cover a single local application process. They do not establish multi-server concurrency, Windows installation, OCR accuracy or production readiness.
