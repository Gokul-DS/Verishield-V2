# 🛡️ VeriShield — AI-Based Fake Identity & Document Screening System

> **Tagline:** *"Screen smarter. Verify with confidence."*

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python)
![Flask](https://img.shields.io/badge/Flask-3.1-black?logo=flask)
![OpenCV](https://img.shields.io/badge/OpenCV-Computer%20Vision-green?logo=opencv)
![OCR](https://img.shields.io/badge/Tesseract-OCR%20%26%20MRZ-orange)
![Database](https://img.shields.io/badge/Database-MSSQL%20%2F%20SQLite-lightgrey?logo=sqlite)
![Reports](https://img.shields.io/badge/Reports-ReportLab%20PDF-red)

---

## 📌 Problem Statement

Border control checkpoints, immigration checkpoints, and high-volume identity verification environments face critical security challenges:
- **Fake & Forged Travel Documents**: Passports, visas, and national IDs with modified dates of birth or altered portrait photographs.
- **Tampered Visa Stamps & Security Seals**: Physical and digital overlays designed to simulate legitimate travel authorisations.
- **Identity Impersonation**: Discrepancies between the physical document holder and the photo presented on the ID.
- **Manual Verification Bottlenecks**: Human screener fatigue, long processing queues, and high document volume.

Current standard verification often relies on purely manual visual inspection and basic database lookups.

**VeriShield** solves this by introducing an intelligent, preliminary automated screening layer that extracts data, evaluates multi-check computer vision image forensics, validates ICAO 9303 checksums, verifies facial similarity, checks duplicate records and watchlists, and outputs an **explainable preliminary risk score** (0–100) to assist authorized human reviewers.

---

## 🧩 The Four Core Modules

```mermaid
flowchart LR
    Doc[Identity Document Upload] --> M1[Module 1: OCR & ICAO MRZ]
    Doc --> M2[Module 2: Document Validation]
    Doc --> M3[Module 3: Image Forensics & ELA]
    Doc --> M4[Module 4: Face Detection & Similarity]
    
    M1 --> Risk[Preliminary Risk Engine]
    M2 --> Risk
    M3 --> Risk
    M4 --> Risk
    
    Risk --> Output[Explainable Score & ReportLab PDF]
```

### Module 1 — OCR Extraction & MRZ Processing
- **Image Preprocessing**: Grayscale conversion, bilateral filtering, Otsu thresholding, morphological noise reduction, and deskewing.
- **OCR Engine**: Tesseract OCR (`pytesseract`) with a transparent Heuristic / Synthetic fallback parser for offline demonstrations.
- **ICAO Doc 9303 MRZ Engine**: Full support for TD1 (3x30 ID cards), TD2 (2x36 Visas), and TD3 (2x44 Passports) with check digit verification using the standard $[7, 3, 1]$ weighting algorithm.

### Module 2 — Document & Consistency Validation
- **Date Validity Rules**: Rejects future dates of birth, checks expiration dates, and calculates document age.
- **Format Validation**: Syntactic regex pattern matching for Passports, Visas, National IDs, and Driving Licences.
- **Cross-Field Consistency**: Cross-verifies form input vs extracted OCR text vs parsed MRZ fields.

### Module 3 — Computer Vision Forensics & Tampering Indicators
- **Image Quality & Blur Analysis**: Laplacian variance computation ($< 100 \implies$ Blurry) and resolution verification ($< 400 \times 300 \implies$ Low Res).
- **Error Level Analysis (ELA)**: Recompression at 90% JPEG quality, computing pixel-wise difference matrices and 16-tile variance ratios to detect localized digital manipulation.
- **Copy-Move Region Detection**: OpenCV ORB feature extraction and brute-force descriptor matching to isolate cloned visual elements within the document.
- **Photo Region Border Gradient**: Evaluates edge sharpness along portrait photograph boundaries to detect cut-and-paste seam anomalies.
- **Stamp & Seal Continuity**: Evaluates ink saturation and edge continuity for Visas and Entry Permits.
- **Metadata & EXIF Forensics**: Extracts editing software tags (Photoshop, GIMP, Paint), camera models, and modification timestamps.

### Module 4 — Face Detection & Similarity Comparison
- Detects whether a portrait face exists on the document.
- Extracts document face region and optional presented live photo.
- Computes normalized color histogram correlation and grayscale structural cosine correlation to output an honest visual similarity indicator (%):
  - $\ge 75\%$ $\implies$ **STRONG SIMILARITY**
  - $50\% - 74\%$ $\implies$ **MODERATE SIMILARITY**
  - $< 50\%$ $\implies$ **LOW SIMILARITY**
- Clearly labelled: *"Face similarity indicator — manual verification required."*

---

## ⚡ Additional Platform Features

1. **Duplicate Screening Engine**: Computes SHA-256 file hashes and matches normalized `(Name, DOB, Document Number)` tuples across historical records.
2. **Configurable Demo Watchlist**: Local demonstration database matching with full CRUD capabilities in the Admin Settings page.
3. **Transparent Risk Engine**: Rule-based scoring strictly capped between 0 and 100 with itemized contributing factor breakdown.
4. **Interactive Document Image Viewer**: Client-side canvas/transform viewer supporting Zoom in/out, Pan/Drag, Rotate $90^\circ$, Reset, Fullscreen, and Bounding Box detection overlays.
5. **ReportLab PDF Generation**: Generates official, publication-quality preliminary screening reports with tables, risk badges, reviewer notes, and legal disclaimers.
6. **Immutable Audit Trail**: Tracks all user actions (`Login`, `Upload`, `Screening`, `Review Decision`, `Report Generated`, `Record Deleted`, `Settings Modified`).
7. **REST API**: Programmatic endpoints for integration with external checkpoint systems (`/api/upload`, `/api/screen`, `/api/screening/<id>`, `/api/dashboard/stats`, etc.).

---

## 💻 Technology Stack

- **Backend**: Python 3.10+, Flask 3.1, Jinja2, Werkzeug
- **Database & ORM**: SQLAlchemy 2.0, Flask-SQLAlchemy (MSSQL support via `pyodbc` with zero-config SQLite fallback)
- **Computer Vision & Forensics**: OpenCV (`opencv-python-headless`), Pillow
- **OCR Engine**: Tesseract OCR (`pytesseract`) + ICAO 9303 Checksum Engine
- **PDF Report Engine**: ReportLab 5.0
- **Testing**: Pytest 9.1
- **Frontend**: Vanilla HTML5, CSS3 (Enterprise Lite Theme with CSS Variables), Vanilla JavaScript

---

## 🚀 Installation & Setup Guide (Windows)

### Step 1: Clone or Navigate to Project
```powershell
cd C:\Users\Gokul\.gemini\antigravity\scratch\verishield
```

### Step 2: Set Up Virtual Environment (Optional but Recommended)
```powershell
python -m venv venv
venv\Scripts\activate
```

### Step 3: Install Dependencies
```powershell
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables
Copy `.env.example` to `.env` (pre-configured with SQLite default):
```powershell
copy .env.example .env
```

To configure **Microsoft SQL Server (MSSQL)**, update `DATABASE_URL` in `.env`:
```env
DATABASE_URL=mssql+pyodbc://username:password@localhost/verishield?driver=ODBC+Driver+17+for+SQL+Server
```

To configure **Tesseract OCR on Windows**:
1. Download and install Tesseract from: `https://github.com/UB-Mannheim/tesseract/wiki`
2. Update `TESSERACT_PATH` in `.env`:
```env
TESSERACT_PATH=C:\Program Files\Tesseract-OCR\tesseract.exe
```
*(Note: If Tesseract is not installed, VeriShield automatically runs the built-in heuristic/synthetic engine for complete offline demonstration resilience).*

---

## 🏃 Running the Application

Start the local development server:
```powershell
python app.py
```
Open your browser and navigate to:
```
http://127.0.0.1:5000
```

### Default Demo Credentials
- **Username**: `admin`
- **Password**: `admin123`

---

## 🧪 Automated Testing

Run the full pytest suite (25 test cases covering Auth, Upload, OCR, MRZ, Validation, Forensics, Face Detection, Duplicate Matching, Watchlist, Risk Engine, API, and PDF Generation):
```powershell
python -m pytest tests/
```

---

## 🎬 1-Click Demonstration Scenarios for Hackathon Judges

VeriShield includes 5 built-in synthetic test scenarios accessible directly from the Dashboard or `/demo/run/<id>`:

| Scenario | Document Specimen | Expected Risk Score | Key Indicator Highlighted |
|---|---|---|---|
| **Scenario 1** | Normal Passport (`ALEX MORGAN`) | **LOW (0–15)** | Valid MRZ, clean layout, all checks PASS |
| **Scenario 2** | Expired Travel Visa (`JORDAN SMITH`) | **MEDIUM (25–35)** | Expired document date warning |
| **Scenario 3** | MRZ Mismatch Passport (`TAYLOR REED`) | **MEDIUM/HIGH (35–55)** | Altered MRZ line vs document text mismatch |
| **Scenario 4** | Tampered ID (`CASEY CHEN`) | **HIGH (60–80)** | Modified DOB patch & ELA compression variance anomaly |
| **Scenario 5** | Watchlist Match (`DEMO SUSPECT ALPHA`) | **HIGH (75–100)** | Flagged record in Configurable Demo Watchlist |

---

## 🌐 REST API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/dashboard/stats` | Returns system-wide screening metrics |
| `GET` | `/api/screening/<id>` | Retrieves detailed JSON results for a screening |
| `GET` | `/api/history` | Returns paginated historical screening records |
| `POST` | `/api/screen` | Programmatic multipart screening pipeline execution |
| `POST` | `/api/review/<id>` | Submits human review decision and notes |
| `GET` | `/api/watchlist` | Returns active demo watchlist records |

---

## 📦 Pushing to Remote GitHub Repository

Use the included 1-click batch script:
```powershell
push_to_github.bat https://github.com/YOUR_USERNAME/verishield.git
```
Or execute manually:
```powershell
git init
git add .
git commit -m "VeriShield AI Document Screening System"
git branch -M main
git remote add origin YOUR_GITHUB_REPOSITORY_URL
git push -u origin main
```

---

## ⚖️ Important Operational Disclaimer & Limitations

VeriShield is an automated decision-support preliminary screening tool. It highlights potential document discrepancies and tampering risk indicators to assist human reviewers. It does **NOT** make definitive legal fraud determinations nor does it authenticate official identity. All final entry, verification, and enforcement determinations remain the exclusive responsibility of authorized human personnel.
