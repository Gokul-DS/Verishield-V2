# VeriShield 2.6 • Evaluation release

## Scope

This build covers the local roles, retention workflow, defensive review, installer source, regression tests and user guide for phases 8–12. It does not deploy a service or change the upstream repository. See USER-GUIDE.md before using a profile. Use synthetic inputs only.

## Defensive review

- A configured owner and explicitly provisioned, enabled members can sign in. The role policy is applied to live HTML and API requests. Role updates and account disablement revoke sessions. A member changing a password no longer signs out the whole team.
- Membership and retention settings are stored inside the open profile. Audit entries record administrative changes without passwords. Raw search URLs are omitted from the desktop request log.
- Retention cleanup rechecks eligibility and the preview fingerprint before applying the batch. Record changes, audit entries and cleanup requests are committed together. Linked files are removed only after their final screening is deleted.
- Direct live execution of app.py is blocked. Use the desktop launcher. Demo mode has different controls and is unsuitable for sensitive data. No production deployment, independent penetration test, code signing or compliance certification has occurred.
- Residual risks include local access to an unlocked screen, in-memory data, temporary files, unencrypted downloads, browser history, backups and an audit log without external tamper protection. No per-case privacy inside a team, enforceable screenshot prevention, remote collaboration or automatic deletion. The 64 MiB image limit and whole-vault writes make this suitable only for small trials.

## Verification

Python 3.12, Linux. 133 tests passed with warnings treated as errors. Chromium exercised the administrator, operator and reviewer in separate browser contexts, including access denial, upload, OCR evidence selection, review, export, deletion and logout. The 390 px viewport included Team, Dashboard, History, Screening and Result. The history table scrolls within its own area. These checks do not cover physical phones, Windows file locking or native setup execution.

The prior 168-image measurements are archived in VERIFICATION.md. They measure synthetic text and date processing. They are not an authentication or forgery detection benchmark. No new model training was performed.

## Developer reproduction

Run from the portable ZIP root folder containing app.py in a fresh Python 3.12 environment. Install requirements.txt and run python -m pytest -q -W error. The synthetic tests use DejaVu Sans or Arial. For browser testing, separately install Playwright and Chromium, then run python qa/browser.py. CHROMIUM_PATH may select an existing Chromium executable.

The optional installer is a per-user x64 Windows file installer. It does not bundle Python or OCR dependencies. Rebuild from the source ZIP using ziglang 0.13.0 with python packaging/build.py PATH_TO_ZIP OUTPUT.exe. The installer omits build sources, QA, tests and archived evaluation files. There is no automatic update mechanism. No Windows execution was available for verification.
