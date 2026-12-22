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

## Extended review branch verification

Run `python qa/workspace_checks.py` from a clean source tree. It selects workspace, account, case ownership, search, report, deletion, role, retention, profile recovery, installer payload and related regression tests. This check does not start inference or measure recognition quality. It uses the project's Python dependencies. Do not treat a passing selection as a full-suite result.

| Additional check | Purpose |
| --- | --- |
| `python qa/review_browser.py` | Two sessions, mobile layout, keyboard navigation, claims, filtered review, assignments, history, audit and a disposable record deletion |
| `python qa/report_browser.py` | Compare browser printing and server PDFs, check masked fields and exercise the non-Latin print path |
| `python qa/report_matrix.py` | Render 192 synthetic reports in both modes and check text continuity, repeated headers, page identifiers and exclusions |
| `python qa/session_lifetime.py` | Wait for the real 900-second idle limit using two local test clients |
| `python qa/session_browser.py` | Exercise a shortened two-minute deadline, deliberate extension and sign-out across tabs |
| `python qa/session_recovery.py` | Hide a draft on a simulated connection problem and check recovery before and after sign-out |
| `python qa/accessibility.py` | Use a local axe-core script to check 14 views at two widths |

Browser checks require Playwright and Chromium. For the last check set AXE_CORE_PATH to the absolute path to a local axe.min.js from axe-core. The checks used axe-core 4.14.1 with WCAG 2 A, AA and 2.1 A, AA rule tags. No automated scan can establish full accessibility compliance. Capture files are optional for report testing. Set VERISHIELD_QA_OUTPUT to a private scratch directory only for synthetic records.

The first real-time inactivity check verified the original 900-second server policy. The later warning and retry code was tested using the accelerated browser cases, explicit clock-boundary tests and the workspace suite. Browser automation uses temporary profiles, never a user's normal profile. No Windows execution, OCR regression result, production certification or deployment is implied.
