<div align="center">

# 🎯 Razorpay GTM Job Change Tracker

**Automated LinkedIn job monitoring, delta detection, and cold outreach generation for Go-To-Market professionals targeting Razorpay.**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Platform: Windows](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)](https://www.microsoft.com/windows)

</div>

---

## 📋 Overview

This project automates the **full GTM intelligence loop** for tracking Razorpay's hiring activity on LinkedIn:

1. **Scrape** — Pull the latest job listings from LinkedIn's public API
2. **Compare** — Diff today's listings against yesterday's saved history
3. **Alert** — Surface only the _new_ roles you haven't seen before
4. **Outreach** — Generate a copy-paste-ready cold email with every new role
5. **Secure** — Scan for PII, encrypt sensitive data, and create encrypted backups

```
┌──────────────────┐     ┌──────────────────┐     ┌──────────────────┐
│  LinkedIn Jobs   │────▶│  Job Tracker      │────▶│  Outreach Email  │
│  (Public API)    │     │  (Delta Engine)   │     │  (daily_outreach │
│                  │     │                   │     │   _list.txt)     │
└──────────────────┘     └────────┬──────────┘     └──────────────────┘
                                  │
                         ┌────────▼──────────┐
                         │  Data Security    │
                         │  (PII Scan +      │
                         │   Fernet Encrypt) │
                         └──────────────────┘
```

---

## 🚀 Quick Start

### Prerequisites

- **Python 3.10+** installed ([download](https://python.org/downloads/))
- **pip** (comes with Python)
- **Windows 10/11** (tested on PowerShell 7)

### Installation

```bash
# 1. Clone the repository
git clone https://github.com/Rohworld/razorpay-gtm-job-tracker.git
cd razorpay-gtm-job-tracker

# 2. (Optional) Create a virtual environment
python -m venv venv
venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt
```

### First Run

```bash
# Run the job tracker
python job_tracker_system.py
```

On the **first run**, the script will:
- Save the hardcoded job list as your baseline (`razorpay_jobs_history.json`)
- Report `0 new jobs` (nothing to compare against yet)
- Generate empty output files

On **subsequent runs** (after updating `CURRENT_JOBS` with fresh data):
- It will detect and surface only the **new** listings
- Generate `daily_new_jobs.json` with structured data
- Append a formatted cold email to `daily_outreach_list.txt`

---

## 📁 Project Structure

```
razorpay-gtm-job-tracker/
│
├── job_tracker_system.py        # Core tracker: scrape → compare → outreach
├── data_security.py             # PII scanner + Fernet encryption + backups
├── requirements.txt             # Python dependencies
├── LICENSE                      # MIT License
├── .gitignore                   # Protects sensitive files from commits
├── README.md                    # You are here
│
├── examples/                    # Sample outputs (safe to commit)
│   ├── sample_daily_new_jobs.json
│   └── sample_outreach_email.txt
│
└── [Generated at runtime — git-ignored]
    ├── razorpay_jobs_history.json   # Historical job baseline
    ├── daily_new_jobs.json          # Latest new-jobs delta
    ├── daily_outreach_list.txt      # Email-ready outreach text
    ├── pii_scan_report.txt          # PII scan findings
    ├── gtm_key.salt                 # Encryption salt (KEEP SAFE)
    └── secure_backups/              # Encrypted ZIP archives
```

---

## 🔧 How It Works

### 1. Job Tracking (`job_tracker_system.py`)

| Function | Purpose |
|----------|---------|
| `load_history()` | Loads the saved job baseline from `razorpay_jobs_history.json` |
| `find_new_jobs()` | Compares current listings against history using `job_id` as the unique key |
| `save_history()` | Persists today's full listing as the new baseline |
| `save_new_jobs()` | Writes new roles to `daily_new_jobs.json` **and** appends an email-ready block to `daily_outreach_list.txt` |
| `main()` | Orchestrates the full pipeline and prints a terminal summary |

**Deduplication:** Each job is uniquely identified by its `job_id` (the LinkedIn posting ID extracted from the URL). A job is "new" only if its `job_id` has never appeared in the history file.

### 2. Data Security (`data_security.py`)

| Function | Purpose |
|----------|---------|
| `scan_for_pii()` | Regex-based scanner for emails, phone numbers, Aadhaar, PAN, addresses, PIN codes |
| `encrypt_data_folder()` | Encrypts all `.json` and `.txt` files in-place using Fernet (AES-128-CBC + HMAC-SHA256) |
| `decrypt_data_folder()` | Reverses encryption (needed for key rotation) |
| `create_secure_backup()` | Creates a timestamped, encrypted ZIP archive in `secure_backups/` |

**Encryption details:**
- Key derivation: PBKDF2-HMAC-SHA256 with 480,000 iterations
- Salt: Randomly generated 16-byte salt stored in `gtm_key.salt`
- Encrypted files use the `.enc` suffix (e.g., `daily_new_jobs.json.enc`)
- Original plaintext is overwritten with zeros before deletion

---

## 📨 Outreach Email Format

Each run appends a self-contained email block to `daily_outreach_list.txt`:

```
============================================================
  Razorpay -- New Job Openings
  Tracked on: 14 July 2026, 08:21 PM
============================================================

Hi [Hiring Manager / Recruiter Name],

I noticed the following new openings at Razorpay and wanted
to reach out. I would love to learn more about these roles:

  1. Product Marketing Manager - AI
     Location : Bengaluru, Karnataka, India
     Posted   : 2026-06-16
     Link     : https://in.linkedin.com/jobs/view/...

  ...

Best regards,
[Your Name]
```

> **Tip:** Replace `[Hiring Manager / Recruiter Name]` and `[Your Name]` before sending. See [`examples/sample_outreach_email.txt`](examples/sample_outreach_email.txt) for a full sample.

---

## 🔒 Security & Encryption

### Running the Security Suite

```bash
python data_security.py
```

The script runs three steps in sequence:

1. **PII Scan** — Read-only scan, generates `pii_scan_report.txt`
2. **Encryption** — Prompts for master password, encrypts files in-place
3. **Backup** — Creates an encrypted ZIP in `secure_backups/`

### Master Password

Your password is **never stored in code**. Recommended storage options:

| Method | How |
|--------|-----|
| **Environment variable** | `$Env:GTM_MASTER_PASS = "your_password"` (per-session) |
| **Windows Credential Manager** | `cmdkey /add:"razorpay_tracker" /user:"gtm" /pass:"<password>"` |
| **Password manager** | Bitwarden, 1Password, KeePass |

### Key Rotation (Every 90 Days)

```bash
# Step 1: Decrypt with OLD password
python -c "from data_security import decrypt_data_folder; decrypt_data_folder('OLD_PASSWORD')"

# Step 2: Delete the salt file
del gtm_key.salt

# Step 3: Re-encrypt with NEW password
python -c "from data_security import encrypt_data_folder; encrypt_data_folder('NEW_PASSWORD')"
```

> ⚠️ **Critical:** Always back up `gtm_key.salt` alongside your password. Without both, decryption is impossible.

---

## 🔄 Daily Workflow

```
Morning Routine:
┌─────────────────────────────────────────────────────────┐
│  1. Scrape fresh listings from LinkedIn (PowerShell)    │
│  2. Update CURRENT_JOBS list in job_tracker_system.py   │
│  3. Run: python job_tracker_system.py                   │
│  4. Review daily_outreach_list.txt                      │
│  5. Copy → Paste → Personalize → Send emails           │
│  6. (Optional) Run: python data_security.py             │
└─────────────────────────────────────────────────────────┘
```

### Scraping Jobs via PowerShell

To pull fresh Razorpay listings without a browser:

```powershell
# Fetch the latest 25 Razorpay job postings in India
$response = Invoke-WebRequest -Uri "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?f_C=3788927&geoId=102713980&start=0" -UseBasicParsing
$response.Content | Out-File -FilePath "raw_jobs.html" -Encoding UTF8
```

Then parse the HTML to extract job IDs, titles, locations, and URLs.

---

## 🎯 Customization

### Track a Different Company

Edit the `CURRENT_JOBS` list in [`job_tracker_system.py`](job_tracker_system.py) with data from a different LinkedIn company page. Change the company ID in the LinkedIn API URL:

```
https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?f_C=COMPANY_ID
```

### Add PII Patterns

Edit the `PII_PATTERNS` list in [`data_security.py`](data_security.py):

```python
PII_PATTERNS = [
    ("Custom Pattern", re.compile(r"your_regex_here")),
    # ... existing patterns
]
```

### Change Backup Location

Edit the `BACKUP_DIR` constant in `data_security.py`:

```python
BACKUP_DIR = Path("D:/Backups/razorpay_tracker")
```

---

## 🛡️ What's Git-Ignored

The `.gitignore` ensures these sensitive files **never** reach GitHub:

| File | Why |
|------|-----|
| `razorpay_jobs_history.json` | Contains scraped job data |
| `daily_new_jobs.json` | Contains job posting details |
| `daily_outreach_list.txt` | May contain contact information |
| `pii_scan_report.txt` | May expose PII findings |
| `gtm_key.salt` | Required for decryption — keep private |
| `*.enc` | Encrypted data files |
| `secure_backups/` | Encrypted backup archives |

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

---

## ⚠️ Disclaimer

This tool is for **personal, educational use only**. It accesses publicly available LinkedIn job listings through their guest API. Please review LinkedIn's [Terms of Service](https://www.linkedin.com/legal/user-agreement) and ensure compliance with their data usage policies before deploying in any professional or commercial context.

---

<div align="center">

**Built for GTM professionals who believe outreach should be systematic, not random.**

</div>
