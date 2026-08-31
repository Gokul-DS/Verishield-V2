# 🛠️ VeriShield — Quick Customization & Configuration Guide

This guide explains how to quickly customize **VeriShield** without needing to search through thousands of lines of code.

---

## 1. 🏷️ Application Name & Tagline

To change the website name, branding, or tagline:
- **Environment Variable**: Modify in `.env`:
  ```env
  APP_NAME="VeriShield"
  APP_TAGLINE="Screen smarter. Verify with confidence."
  ```
- **Code Location**: [config.py](file:///C:/Users/Gokul/.gemini/antigravity/scratch/verishield/config.py) lines 12–13.

---

## 2. 🎨 UI Theme & Primary Colors

To change the primary accent color, dark sidebar theme, or border styles:
- **File**: [static/css/style.css](file:///C:/Users/Gokul/.gemini/antigravity/scratch/verishield/static/css/style.css) lines 1–22:
  ```css
  :root {
      --primary-color: #2563eb;       /* Primary Accent Blue */
      --primary-hover: #1d4ed8;       /* Primary Button Hover */
      --primary-light: #eff6ff;       /* Light Background Tint */
      --bg-color: #f8fafc;            /* Global Background */
      --sidebar-bg: #0f172a;          /* Dark Sidebar */
      --card-bg: #ffffff;             /* Card Containers */
      --radius-md: 10px;              /* Border Radius */
  }
  ```

---

## 3. ⚖️ Risk Scoring Weights & Thresholds

To adjust risk score point impacts or severity thresholds:
- **File**: [config.py](file:///C:/Users/Gokul/.gemini/antigravity/scratch/verishield/config.py) lines 38–54:
  ```python
  # Risk Scoring Weights (Capped at 100)
  RISK_WEIGHT_EXPIRED_DOC = 25          # Expired Document (+25)
  RISK_WEIGHT_REQUIRED_MISSING = 10     # Missing Mandatory Field (+10)
  RISK_WEIGHT_OCR_MRZ_MISMATCH = 20     # OCR vs MRZ Text Mismatch (+20)
  RISK_WEIGHT_TAMPERING = 20            # Image Forensics / ELA Tampering (+20)
  RISK_WEIGHT_PHOTO_CONCERN = 15        # Photo Region Border Anomaly (+15)
  RISK_WEIGHT_MRZ_CHECKSUM_FAIL = 15    # ICAO 9303 Checksum Mismatch (+15)
  RISK_WEIGHT_DUPLICATE_RECORD = 15     # Duplicate Record Detected (+15)
  RISK_WEIGHT_WATCHLIST_MATCH = 30      # Demo Watchlist Match (+30)
  RISK_WEIGHT_FACE_MISMATCH = 20        # Face Similarity Divergence (+20)
  RISK_WEIGHT_LOW_IMAGE_QUALITY = 10    # Blurry or Low-Res Document (+10)

  # Risk Categorization Thresholds
  RISK_THRESHOLD_LOW = 30               # 0–29: LOW RISK
  RISK_THRESHOLD_MEDIUM = 60            # 30–59: MEDIUM RISK, 60–100: HIGH RISK
  ```

---

## 4. 🗄️ Database Configuration (MSSQL & SQLite)

- **SQLite (Default / Zero-Config Local Demonstration)**:
  ```env
  DATABASE_URL=sqlite:///verishield.db
  ```
- **Microsoft SQL Server (MSSQL)**:
  ```env
  DATABASE_URL=mssql+pyodbc://sa:YourStrongPassword123@localhost/verishield?driver=ODBC+Driver+17+for+SQL+Server
  ```

---

## 5. 🔍 Tesseract OCR Path (Windows)

If Tesseract is installed at a custom Windows location:
- **File**: `.env`:
  ```env
  TESSERACT_PATH=C:\Program Files\Tesseract-OCR\tesseract.exe
  ```
- If Tesseract is not installed, VeriShield automatically runs the transparent Heuristic / Synthetic OCR engine.

---

## 6. 👤 Default Admin & Demo Account

- **Environment Variables** in `.env`:
  ```env
  DEFAULT_ADMIN_USER=admin
  DEFAULT_ADMIN_EMAIL=admin@verishield.local
  DEFAULT_ADMIN_PASSWORD=admin123
  ```

---

## 7. 🚨 Demo Watchlist Records

To add or modify predefined demo watchlist records:
- **File**: [database.py](file:///C:/Users/Gokul/.gemini/antigravity/scratch/verishield/database.py) lines 35–65 in `seed_initial_data()`, or use the **Settings Page UI** (`/settings`) to add/remove records dynamically.

---

## 8. 📄 Supported Document Types & Formats

- **File**: [config.py](file:///C:/Users/Gokul/.gemini/antigravity/scratch/verishield/config.py) line 22:
  ```python
  ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf'}
  MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10 MB Max Upload Limit
  ```
- **Document Types Supported**:
  - `Passport` (ICAO Doc 9303 TD3 44-char MRZ)
  - `Visa` (TD2 / Ink Stamp Inspection)
  - `National ID` (TD1 30-char MRZ)
  - `Driving License` (Format Regex & Validity)
  - `Permit` (Residence / Entry Permit)
