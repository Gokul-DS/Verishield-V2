# VeriShield V2

VeriShield is a local prototype for **preliminary document screening and human review**. It starts in live mode with an empty database. It reads the uploaded image using the pretrained PP-OCRv6 neural text detector and recognizer through RapidOCR and ONNX Runtime on CPU. The model weights are included in the RapidOCR package. No account with a model provider or API key is needed.

## Problem statement

Border control checkpoints, immigration checkpoints, and high-volume identity verification environments face critical security challenges.

- **Fake & Forged Travel Documents**: Passports, visas, and national IDs with modified dates of birth or altered portrait photographs.
- **Tampered Visa Stamps & Security Seals**: Physical and digital overlays designed to simulate legitimate travel authorisations.
- **Identity Impersonation**: Discrepancies between the physical document holder and the photo presented on the ID.
- **Manual Verification Bottlenecks**: Human screener fatigue, long processing queues, and high document volume.

## Run on a Windows laptop

1. Install 64-bit Python 3.12 with the Windows launcher. Extract the entire ZIP to a writable local folder.
2. Double-click **Start-VeriShield.bat**. Internet is needed for the initial dependency and model installation. Keep the console open.
3. On first launch, type a new password of at least 12 characters twice. Password input is hidden. The administrator username defaults to **admin**.
4. Open [the local application](http://127.0.0.1:5000/) if the browser does not open automatically. Sign in, choose **New Screening**, and upload a scan you have permission to process.
5. Select the document type. Leave unknown details blank. Choose **Start Intelligent Screening Pipeline**. Open **Overlays** and expand the recognized text to compare the readings against the scan.
6. Inspect any warnings, save reviewer notes and download a preliminary PDF if needed. Stop the server with Ctrl+C.

For manual setup on any supported system, use a Python 3.12 virtual environment.

```sh
python -m venv .venv
# On Windows in PowerShell
.\.venv\Scripts\Activate.ps1
# On Linux or macOS use source .venv/bin/activate instead
python -m pip install -r requirements.txt
python app.py
```

## What the system measures

| Stage | Evidence and limits |
| --- | --- |
| OCR | A JPG, PNG or the first embedded image of a scanned PDF is read locally. Export an individual page as PNG for mixed or multi-page files. Blank or unreadable images return an error. The app never generates replacement evidence in live mode. |
| Field extraction | Rules extract common printed English labels, numbers and dates. Compare the text regions and confidence values with the original. The mean is a recognition score across returned regions, not an accuracy measurement. OCR can miss whole regions. |
| MRZ | The parser checks common fixed-length TD1, TD2 and TD3 layouts and applicable check digits. Missing or unsupported layouts, extended document numbers, OCR errors and century ambiguity require manual review. Matching check digits cannot establish authenticity. |
| Image checks | OpenCV checks blur, compression differences, repeated features and portrait boundaries. These heuristics can flag ordinary edits and recompression. Ink colour cannot establish seal authenticity. |
| Portrait | A frontal-face cascade marks possible portraits. Reviewers compare the two images themselves. There is no live identity similarity score, liveness test or chip verification. |
| Records | Duplicate checks use local file hashes, document numbers and name/date comparisons. No external watchlist or issuing authority is queried. |
| Review | Rule weights rank available indicators. Missing required scan fields, an unreadable passport MRZ or low-confidence OCR can withhold the displayed score and return **UNRATED**. The underlying rule points are kept for audit. Only a human updates review decisions. |

The score is not a fraud probability. This project has no trained genuine-versus-forged classifier or measured real-world forgery detection rate. Before using it for real decisions, evaluate authorized, labeled genuine and altered documents with independent ground truth. Keep all scans of each identity in a single split. Report field accuracy, MRZ read rate, missed alterations, false alarms and abstention rate separately for each document family and capture condition. Do not use the output alone to clear or reject anyone.

## Local storage and modes

- The default live directory is `~/.verishield` (on Windows, `%USERPROFILE%\.verishield`). It contains a SQLite database, scans, optional comparison photos, processed images, OCR readings and reports. Records persist until manually removed. Downloads may also exist separately. The app does not encrypt these files or enforce a retention period. Use a private, access-controlled computer. Never commit uploads or databases.
- `VERISHIELD_DATA_DIR` selects a private directory. For a noninteractive first start, set `LIVE_ADMIN_PASSWORD` securely in the environment. A live database override must use `LIVE_DATABASE_URL`. Use a new, empty database. Always keep the live and demo stores separate.
- The launcher forces live mode. Only an explicit `DEMO_MODE=true` with manual startup enables the legacy demonstration scenarios. They use fictional data and separate storage. Do not submit real documents in demo mode. The repository's legacy demo database and sample images are excluded from the live ZIP.
- Keep the server on loopback. The local Flask app is intended for evaluation, with no production hardening or agency integration. The API requires an authenticated Flask session in live mode.

## Tests and API

Run `python -m pytest -q` in the virtual environment. Legacy tests use generated fixtures. Live tests include blank-image inference, restricted demo access, date conflicts, missing evidence and MRZ regressions. Passing these tests does not measure fraud detection accuracy.

After signing in, submit multipart form data to `POST /api/screen` with `document_file` and `document_type`. Optional fields include `presented_face_file`, `document_number`, `full_name`, `dob`, `expiry_date`, `gender` and `nationality`. Read details at `GET /api/screening/<id>` or download `GET /report/<id>/download`. An unrated response has a null risk score. Live watchlist status is null.

## References

- [RapidOCR](https://github.com/RapidAI/RapidOCR) and [ONNX Runtime](https://onnxruntime.ai/)
- ICAO Doc 9303 field layouts for [TD3](https://www.icao.int/sites/default/files/publications/DocSeries/9303_p4_cons_en.pdf), [TD1](https://www.icao.int/sites/default/files/publications/DocSeries/9303_p5_cons_en.pdf) and [TD2](https://www.icao.int/sites/default/files/publications/DocSeries/9303_p6_cons_en.pdf)
