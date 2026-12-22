# VeriShield 2.6 | Local team release

**Contributor** — Rijo Arul Joshwin S S (@rijoaruljoshwin-ai)

Local screening prototype for synthetic examples and human review. No identity, authenticity or fraud decision is certified.

Open **Review queue** to find pending cases, manual checks and screenings at least 24 hours old. See the [operator guide](USER-GUIDE.md#work-through-the-review-queue).

### Team review workflow

Administrators can check open work and [assign cases](USER-GUIDE.md#distribute-work-as-an-administrator) in **Team and retention**. Reviewers can also claim work themselves. **Save and open next** follows the current filters, skips other owners and stops at the end. A claim reserves decision editing and leaves shared evidence visible to everyone with access to the profile.

For synthetic test coverage and limitations, see [Review checks](qa/REVIEW-CHECKS.md) in the source tree. The optional Windows installer contains runtime files only.

### Reports and audit

[Choose a detailed report or internal case summary](USER-GUIDE.md#choose-an-export). Both previews share the same report fields with the A4 PDF renderer. Administrators can [filter local audit events](USER-GUIDE.md#find-prior-work) by linked case, action and date.

## Windows quick start

1. Install 64-bit Python 3.12 with the Windows launcher. Extract the whole ZIP to a private writable folder. Do not run from inside the ZIP.
2. Open Start-VeriShield.bat from the folder containing app.py. The first run downloads packages and the OCR model. Keep the console open. Optionally run Create-Shortcut.bat once after choosing a permanent folder.
3. Choose C for a new profile. Enter a simple name such as review1. Create a vault passphrase and then a separate browser password, each at least 12 characters. Input is hidden. Save both securely. No password recovery is included.
4. In the automatically opened browser, sign in using the profile name and browser password. If needed, open the local URL printed in the console. It changes each launch.
5. Choose New screening and upload samples/expired.png. Inspect the expiry reading against the original, save a review, export a PDF, then delete the test record in History. Try samples/blank.png and expect no record.
6. Sign out, close the browser tab and press Ctrl+C in the console to close the profile. Reopen with O. Switching users means closing the existing process and starting another profile.

## Scope and storage

Use desktop.py through the launcher. Direct live startup through app.py is blocked. Only desktop.py unlocks encrypted storage. Profiles use separate vault files under %USERPROFILE%/.verishield-profiles. Phase 4 data is not imported. Opening an existing vault adds team and policy tables. Back up the closed vault first. Profile names are visible. Browser password changes do not change the vault passphrase.

One local administrator per profile, one local process per profile. The administrator can create operators and reviewers within that profile. See USER-GUIDE.md before sharing access. The launcher uses in-memory SQLite and saves encrypted snapshots with the cryptography library (Fernet, Scrypt-derived key). Back up the closed vault to private storage. A failed save can lose unsaved changes. The profile is decrypted in process memory while open, including after browser logout. Temporary processing files can remain after crashes. Downloads, source documents, OS swap and backups are outside vault protection. Deletion is logical, not forensic erasure.

Image storage is capped at 64 MiB per profile. The whole database is serialized for saves, including audit writes. This is intended for small local evaluations. No production security audit or Windows runtime certification has been performed.

## Analysis changes

The application flags expiry on or before birth and a mismatch between the printed number and a checksum-valid machine-readable number. These checks trigger human review. Test fixtures exercise both positive and negative conditions. They do not measure forgery detection.

## What the system measures

| Stage | Evidence and limits |
| --- | --- |
| OCR | A JPG, PNG or a single embedded scan from a single-page PDF is read locally. Export an individual page as PNG for mixed or multi-page files. Blank or unreadable images return an error. The app never generates replacement evidence in live mode. |
| Field extraction | Rules extract common printed English labels, numbers and dates. Compare the text regions and confidence values with the original. The mean is a recognition score across returned regions, not an accuracy measurement. OCR can miss whole regions. |
| MRZ | The parser checks common fixed-length TD1, TD2 and TD3 layouts and applicable check digits. Missing or unsupported layouts, extended document numbers, OCR errors and century ambiguity require manual review. Matching check digits cannot establish authenticity. |
| Image checks | OpenCV checks blur, compression differences, repeated features and portrait boundaries. These heuristics can flag ordinary edits and recompression. Ink colour cannot establish seal authenticity. |
| Portrait | A frontal-face cascade marks possible portraits. Reviewers compare the two images themselves. There is no live identity similarity score, liveness test or chip verification. |
| Records | Duplicate checks use local file hashes, document numbers and name/date comparisons. No external watchlist or issuing authority is queried. |
| Review | Rule weights rank available indicators. Missing required scan fields, an unreadable passport MRZ or low-confidence OCR can withhold the displayed score and return **UNRATED**. The underlying rule points are kept for audit. Only a human updates review decisions. |

The score is not a fraud probability. This project has no trained genuine-versus-forged classifier or measured real-world forgery detection rate. Before using it for real decisions, evaluate authorized, labeled genuine and altered documents with independent ground truth. Keep all scans of each identity in a single split. Report field accuracy, MRZ read rate, missed alterations, false alarms and abstention rate separately for each document family and capture condition. Do not use the output alone to clear or reject anyone.

## Tests and API

For live requests keep the session cookie. GET /login and use the hidden _csrf value on login. After signing in get a fresh token from /dashboard. Send it with every POST as the _csrf form field or X-CSRF-Token header. Logout uses POST.

Run `python -m pytest -q` in the virtual environment. Legacy tests use generated fixtures. Live tests include blank-image inference, restricted demo access, date conflicts, missing evidence and MRZ regressions. Passing these tests does not measure fraud detection accuracy.

After signing in, submit multipart form data to `POST /api/screen` with `document_file` and `document_type`. Optional fields include `presented_face_file`, `document_number`, `full_name`, `dob`, `expiry_date`, `gender` and `nationality`. Read details at `GET /api/screening/<id>` or download `GET /report/<id>/download`. An unrated response has a null risk score. Live watchlist status is null.

## References

- [RapidOCR](https://github.com/RapidAI/RapidOCR) and [ONNX Runtime](https://onnxruntime.ai/)
- ICAO Doc 9303 field layouts for [TD3](https://www.icao.int/sites/default/files/publications/DocSeries/9303_p4_cons_en.pdf), [TD1](https://www.icao.int/sites/default/files/publications/DocSeries/9303_p5_cons_en.pdf) and [TD2](https://www.icao.int/sites/default/files/publications/DocSeries/9303_p6_cons_en.pdf)

## Historical Phase 5 synthetic benchmark (same Phase 4 fixtures)

Run python benchmark.py using the installed environment. This rewrites benchmark-results.json. The archived benchmark-baseline.json records the pre-adjustment comparison. Both use 36 generated text cards, six expiration labels and six render conditions with a fixed cutoff of 22 December 2026. The local test used DejaVu Sans. Font substitutions and runtime changes can affect results.

The original run read 29 expiry dates exactly. With contrast adjustment, 35 matched, 18 expired and 17 unexpired. One unexpired tiny-text example was unreadable. No opposite expiry classifications were observed among readable dates. Both names and birth dates matched on all 36 enhanced runs. One layout, three names and repeated dates make this a regression check only. The benchmark compares extracted dates with a fixed date independently from the live application's current date. It does not test authenticity, identity, forgery detection, or model performance on real documents.

The contrast adjustment is an OCR preprocessing step. It leaves the stored original unchanged and triggers manual review. The underlying model was not retrained.

## Scan quality release

See VERIFICATION.md for evaluation scope, failed experiments and reproducibility. Start-VeriShield.bat launches the same private profile workflow as Phase 5. Use a fresh profile for evaluation and keep a backup of closed vaults. Only use synthetic samples. The new date, quality and name checks apply to new screenings. They do not retroactively rescore saved cases.

JPG and PNG images are limited to 16 megapixels and the request body to 10 MiB by default. Only one embedded image on one unencrypted PDF page is accepted. This is image extraction, not PDF rendering. Vector objects, annotations and text layers are outside the screening. Export the complete visible page as PNG when necessary.
