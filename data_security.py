"""
============================================================
  Data Security Utility -- Razorpay GTM Job Tracker
============================================================
  File    : data_security.py
  Created : 2026-07-14

  PURPOSE:
  --------
  Three independent security functions you can run together
  or call individually:

    1. scan_for_pii()        -- Flags PII in .json/.txt files
    2. encrypt_data_folder() -- Fernet-encrypts files in place
    3. create_secure_backup()-- Zips + encrypts to a backup dir

  HOW TO RUN:
  -----------
      python data_security.py

  DEPENDENCIES:
  -------------
  Install once with:
      pip install cryptography

  ============================================================
  MASTER PASSWORD GUIDANCE
  ============================================================
  Your password is used to *derive* the Fernet key via
  PBKDF2-HMAC-SHA256. Never hard-code it here. Instead:

  GOOD options for storing your master password:
    - A local password manager (Bitwarden, 1Password, KeePass)
    - Windows Credential Manager (built-in, no install needed):
        cmdkey /add:"razorpay_tracker" /user:"gtm" /pass:"<YOUR_PASS>"
      Retrieve with:
        cmdkey /list
    - Environment variable (per-session, not persisted to disk):
        $Env:GTM_MASTER_PASS = "your_password"
      Then read in Python with: os.environ["GTM_MASTER_PASS"]

  NEVER:
    - Hard-code it in this file
    - Commit it to version control
    - Store it in the same folder as the encrypted files

  ============================================================
  KEY ROTATION GUIDE
  ============================================================
  When to rotate: every 90 days, or if you suspect the
  password was ever exposed.

  Step-by-step rotation:
    1. DECRYPT all files with the OLD password first:
         Run: decrypt_data_folder(old_password, DATA_DIR)
         (a decrypt_data_folder() function is provided below)
    2. Confirm plaintext files look correct.
    3. Change your password in your password manager.
    4. ENCRYPT again with the NEW password:
         Run: encrypt_data_folder(new_password, DATA_DIR)
    5. Delete or overwrite the old salt file (KEY_SALT_FILE).
       A new salt is auto-generated on the next encrypt run.
    6. Test decryption once with the new password to confirm.

  IMPORTANT: Keep a copy of the salt file (gtm_key.salt)
  alongside your password. Without both, decryption is
  impossible -- even with the correct password.
============================================================
"""

import os
import re
import json
import zipfile
import shutil
import getpass
from pathlib import Path
from datetime import datetime

# Cryptography library -- install with: pip install cryptography
try:
    from cryptography.fernet import Fernet, InvalidToken
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.backends import default_backend
    import base64
    import secrets
except ImportError:
    raise SystemExit(
        "\n[ERROR] The 'cryptography' library is not installed.\n"
        "Fix: run  pip install cryptography  then re-run this script.\n"
    )


# ==================================================================
# CONFIGURATION
# ==================================================================

# Folder whose .json and .txt files will be scanned / encrypted
DATA_DIR = Path(__file__).parent   # Same folder as this script

# Where encrypted backups will be written
BACKUP_DIR = Path(__file__).parent / "secure_backups"

# File that stores the PBKDF2 salt (non-secret, but must be kept)
# alongside your encrypted files so decryption is possible later
KEY_SALT_FILE = DATA_DIR / "gtm_key.salt"

# Extensions treated as sensitive data files
SENSITIVE_EXTENSIONS = {".json", ".txt"}

# Encrypted files get this suffix appended (e.g. jobs.json -> jobs.json.enc)
ENC_SUFFIX = ".enc"

# PII scan report output
PII_REPORT_FILE = DATA_DIR / "pii_scan_report.txt"


# ==================================================================
# SECTION 1 -- PII DETECTION PATTERNS
# ==================================================================
# Add or remove patterns here to tune the scanner.
# Each entry is: (label, compiled_regex)
# ==================================================================

PII_PATTERNS = [
    # Personal email addresses (excludes LinkedIn/company domains)
    (
        "Personal Email",
        re.compile(
            r"[a-zA-Z0-9._%+\-]+@(?!linkedin\.com|razorpay\.com|gmail\.com$)"
            r"[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}",
            re.IGNORECASE,
        ),
    ),
    # Any email (broader catch-all, including Gmail etc.)
    (
        "Email Address",
        re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", re.IGNORECASE),
    ),
    # Indian mobile numbers: 10 digits starting with 6-9, optional +91 prefix
    (
        "Phone (IN)",
        re.compile(r"(?:\+91[\s\-]?)?[6-9]\d{9}"),
    ),
    # International phone: +<country_code> then digits, spaces, dashes
    (
        "Phone (Intl)",
        re.compile(r"\+\d{1,3}[\s\-]?\(?\d{1,4}\)?[\s\-]?\d{3,4}[\s\-]?\d{4}"),
    ),
    # Aadhaar card (12 digits, often space-separated in groups of 4)
    (
        "Aadhaar",
        re.compile(r"\b\d{4}\s\d{4}\s\d{4}\b"),
    ),
    # PAN card: 5 letters, 4 digits, 1 letter (e.g. ABCDE1234F)
    (
        "PAN Card",
        re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),
    ),
    # Physical address signals: flat/plot/house + number pattern
    (
        "Street Address",
        re.compile(
            r"(?:flat|plot|house|no\.?|door|block|sector|h\.?no\.?)"
            r"\s*[\#\-]?\s*\d+",
            re.IGNORECASE,
        ),
    ),
    # Indian PIN codes (6-digit postal codes)
    (
        "PIN Code",
        re.compile(r"\b[1-9]\d{5}\b"),
    ),
]


# ==================================================================
# FUNCTION 1: scan_for_pii
# ==================================================================

def scan_for_pii(
    target_dir: Path = DATA_DIR,
    extensions: set = SENSITIVE_EXTENSIONS,
    report_file: Path = PII_REPORT_FILE,
) -> dict:
    """
    Scans all .json and .txt files in target_dir for PII patterns.

    For each match found, records:
      - File path
      - Line number
      - PII type (e.g. "Email Address", "Phone (IN)")
      - The matched text (truncated for safety)

    Results are printed to the terminal AND written to pii_scan_report.txt.
    No file content is modified -- this is a READ-ONLY scan.

    Args:
        target_dir  : Directory to scan.
        extensions  : Set of file extensions to inspect.
        report_file : Path to write the text report to.

    Returns:
        Dict mapping filepath -> list of finding dicts.
    """
    print("\n" + "=" * 60)
    print("  [STEP 1] PII Scan")
    print("=" * 60)
    print(f"  Scanning: {target_dir}")
    print(f"  File types: {', '.join(extensions)}\n")

    all_findings = {}   # filepath -> [{"line": N, "type": str, "match": str}]
    files_scanned = 0
    total_hits = 0

    for fpath in sorted(target_dir.rglob("*")):
        # Skip encrypted files, this script itself, and backup dirs
        if fpath.suffix == ENC_SUFFIX:
            continue
        if fpath.name == report_file.name or fpath.name == Path(__file__).name:
            continue
        if BACKUP_DIR in fpath.parents:
            continue
        if fpath.suffix not in extensions:
            continue
        if not fpath.is_file():
            continue

        files_scanned += 1
        file_findings = []

        try:
            text = fpath.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            print(f"  [WARN] Could not read {fpath.name}: {e}")
            continue

        for line_no, line in enumerate(text.splitlines(), start=1):
            for label, pattern in PII_PATTERNS:
                for match in pattern.finditer(line):
                    matched_text = match.group()
                    # Redact middle of match for terminal display
                    safe_display = _redact_middle(matched_text)
                    file_findings.append({
                        "line":    line_no,
                        "type":    label,
                        "match":   matched_text,   # Full match in report
                        "display": safe_display,   # Redacted for terminal
                    })
                    total_hits += 1

        if file_findings:
            all_findings[str(fpath)] = file_findings
            print(f"  [!] {fpath.name} -- {len(file_findings)} potential PII hit(s)")
            for f in file_findings:
                print(f"       Line {f['line']:>4}  [{f['type']}]  {f['display']}")
        else:
            print(f"  [OK] {fpath.name} -- clean")

    print(f"\n  Summary: {files_scanned} file(s) scanned, {total_hits} PII hit(s) found")

    # --- Write detailed report to file ---
    _write_pii_report(all_findings, report_file, files_scanned, total_hits)

    return all_findings


def _redact_middle(text: str) -> str:
    """Redacts the middle portion of a match for safe terminal display."""
    if len(text) <= 6:
        return "*" * len(text)
    return text[:3] + "*" * (len(text) - 6) + text[-3:]


def _write_pii_report(findings: dict, report_file: Path, scanned: int, hits: int) -> None:
    """Writes the full PII scan report to a text file."""
    lines = []
    lines.append("=" * 60)
    lines.append("  PII SCAN REPORT -- Razorpay GTM Job Tracker")
    lines.append(f"  Generated : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"  Files scanned  : {scanned}")
    lines.append(f"  Total PII hits : {hits}")
    lines.append("=" * 60)
    lines.append("")

    if not findings:
        lines.append("  No PII patterns detected. All files appear clean.")
    else:
        lines.append("  ACTION REQUIRED: Review the matches below.")
        lines.append("  For each hit, decide: REDACT, KEEP, or FALSE POSITIVE.")
        lines.append("")

        for filepath, file_findings in findings.items():
            lines.append(f"  File: {Path(filepath).name}")
            lines.append(f"  Path: {filepath}")
            lines.append("-" * 40)
            for f in file_findings:
                lines.append(
                    f"    Line {f['line']:>4}  [{f['type']:20s}]  {f['match']}"
                )
            lines.append("")

    lines.append("")
    lines.append("-" * 60)
    lines.append("  NOTE: Matches are NOT automatically redacted.")
    lines.append("  Edit files manually, then re-run the scan to confirm clean.")
    lines.append("-" * 60)

    report_file.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n  [OK] Full report saved -> {report_file.name}")


# ==================================================================
# KEY DERIVATION HELPER
# ==================================================================

def _derive_key(password: str, salt: bytes) -> bytes:
    """
    Derives a 32-byte Fernet-compatible key from a password + salt
    using PBKDF2-HMAC-SHA256 with 480,000 iterations.

    The iteration count meets the OWASP 2024 recommendation for
    PBKDF2-SHA256 (>=210,000 for interactive logins; we use more
    since this is a local encryption tool, not a web login).

    Args:
        password : Master password string.
        salt     : Random 16-byte salt (must be the same salt used
                   during encryption when decrypting).

    Returns:
        URL-safe base64-encoded 32-byte key (Fernet-compatible).
    """
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=480_000,
        backend=default_backend(),
    )
    return base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8")))


# ==================================================================
# FUNCTION 2: encrypt_data_folder
# ==================================================================

def encrypt_data_folder(
    password: str,
    target_dir: Path = DATA_DIR,
    extensions: set = SENSITIVE_EXTENSIONS,
) -> None:
    """
    Encrypts all .json and .txt files in target_dir IN PLACE using
    Fernet symmetric encryption with a password-derived key.

    Each plaintext file (e.g. jobs.json) is replaced by an encrypted
    version (jobs.json.enc). The original plaintext file is securely
    deleted after successful encryption.

    The PBKDF2 salt is stored in gtm_key.salt -- keep this file!
    Without it + your password, decryption is impossible.

    KEY ROTATION: See the header docstring at the top of this file.

    Args:
        password   : Master password to derive the encryption key.
        target_dir : Folder to encrypt (default: DATA_DIR).
        extensions : File extensions to encrypt.
    """
    print("\n" + "=" * 60)
    print("  [STEP 2] Encrypt Data Folder")
    print("=" * 60)
    print(f"  Target: {target_dir}\n")

    # --- Generate or load salt ---
    if KEY_SALT_FILE.exists():
        salt = KEY_SALT_FILE.read_bytes()
        print(f"  [OK] Salt loaded from {KEY_SALT_FILE.name}")
    else:
        salt = secrets.token_bytes(16)
        KEY_SALT_FILE.write_bytes(salt)
        print(f"  [OK] New salt generated -> {KEY_SALT_FILE.name}")
        print("       IMPORTANT: Back up this salt file with your encrypted data.")

    key  = _derive_key(password, salt)
    fern = Fernet(key)

    encrypted_count = 0
    skipped_count   = 0

    for fpath in sorted(target_dir.rglob("*")):
        # Skip encrypted files, the script itself, the salt, the report
        if fpath.suffix == ENC_SUFFIX:
            continue
        if fpath.name in {Path(__file__).name, KEY_SALT_FILE.name, PII_REPORT_FILE.name}:
            continue
        if BACKUP_DIR in fpath.parents:
            continue
        if fpath.suffix not in extensions:
            continue
        if not fpath.is_file():
            continue

        enc_path = fpath.with_suffix(fpath.suffix + ENC_SUFFIX)

        try:
            plaintext  = fpath.read_bytes()
            ciphertext = fern.encrypt(plaintext)
            enc_path.write_bytes(ciphertext)

            # Overwrite original with zeros before deleting (basic secure erase)
            fpath.write_bytes(b"\x00" * len(plaintext))
            fpath.unlink()

            print(f"  [ENC] {fpath.name}  ->  {enc_path.name}")
            encrypted_count += 1

        except Exception as e:
            print(f"  [ERR] Could not encrypt {fpath.name}: {e}")
            skipped_count += 1

    print(f"\n  Done. {encrypted_count} file(s) encrypted, {skipped_count} skipped.")


# ==================================================================
# FUNCTION 3: decrypt_data_folder  (for key rotation / access)
# ==================================================================

def decrypt_data_folder(
    password: str,
    target_dir: Path = DATA_DIR,
) -> None:
    """
    Decrypts all .enc files in target_dir back to plaintext.

    Use this BEFORE rotating your encryption key (Step 1 of rotation).
    Each .json.enc file is restored to .json; the .enc file is removed.

    Args:
        password   : The SAME password used during encryption.
        target_dir : Folder containing .enc files.
    """
    print("\n" + "=" * 60)
    print("  [DECRYPT] Restoring Plaintext Files")
    print("=" * 60)

    if not KEY_SALT_FILE.exists():
        print(f"  [ERROR] Salt file not found: {KEY_SALT_FILE}")
        print("  Cannot decrypt without the original salt. Aborting.")
        return

    salt = KEY_SALT_FILE.read_bytes()
    key  = _derive_key(password, salt)
    fern = Fernet(key)

    decrypted_count = 0

    for fpath in sorted(target_dir.rglob(f"*{ENC_SUFFIX}")):
        if BACKUP_DIR in fpath.parents:
            continue

        # Remove the .enc suffix to get the original filename
        original_path = fpath.with_suffix("")

        try:
            ciphertext = fpath.read_bytes()
            plaintext  = fern.decrypt(ciphertext)
            original_path.write_bytes(plaintext)
            fpath.unlink()
            print(f"  [DEC] {fpath.name}  ->  {original_path.name}")
            decrypted_count += 1

        except InvalidToken:
            print(f"  [ERR] {fpath.name}: Wrong password or corrupted file. Skipped.")
        except Exception as e:
            print(f"  [ERR] {fpath.name}: {e}")

    print(f"\n  Done. {decrypted_count} file(s) decrypted.")


# ==================================================================
# FUNCTION 4: create_secure_backup
# ==================================================================

def create_secure_backup(
    password: str,
    target_dir: Path = DATA_DIR,
    backup_dir: Path = BACKUP_DIR,
) -> None:
    """
    Creates a timestamped, encrypted ZIP archive of all sensitive files
    in target_dir (both plaintext data files AND already-encrypted .enc
    files) and saves it to backup_dir.

    The archive itself is Fernet-encrypted, so even if the .zip is
    opened by someone, the contents are unreadable without the password.

    Backup filename format:
        gtm_backup_YYYYMMDD_HHMMSS.zip.enc

    Args:
        password   : Master password (same as encryption key).
        target_dir : Folder to back up.
        backup_dir : Destination for the encrypted archive.
    """
    print("\n" + "=" * 60)
    print("  [STEP 3] Secure Backup")
    print("=" * 60)

    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamp  = datetime.now().strftime("%Y%m%d_%H%M%S")
    zip_path   = backup_dir / f"gtm_backup_{timestamp}.zip"
    enc_path   = backup_dir / f"gtm_backup_{timestamp}.zip.enc"

    # --- Files to include in the backup ---
    files_to_backup = []
    for fpath in sorted(target_dir.rglob("*")):
        if not fpath.is_file():
            continue
        if BACKUP_DIR in fpath.parents:
            continue                          # Don't back up old backups
        if fpath.name == Path(__file__).name:
            continue                          # Don't back up this script
        # Include data files AND salt file (needed for decryption)
        files_to_backup.append(fpath)

    if not files_to_backup:
        print("  [WARN] No files found to back up. Aborting.")
        return

    # --- Step A: Create ZIP archive ---
    print(f"  Creating archive: {zip_path.name}")
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fpath in files_to_backup:
            arcname = fpath.relative_to(target_dir)  # Store relative paths
            zf.write(fpath, arcname)
            print(f"    + {arcname}")

    zip_size_kb = zip_path.stat().st_size / 1024
    print(f"\n  Archive size: {zip_size_kb:.1f} KB")

    # --- Step B: Encrypt the ZIP ---
    if not KEY_SALT_FILE.exists():
        # Generate salt if not already present
        salt = secrets.token_bytes(16)
        KEY_SALT_FILE.write_bytes(salt)
        print(f"  [OK] New salt generated -> {KEY_SALT_FILE.name}")
    else:
        salt = KEY_SALT_FILE.read_bytes()

    key  = _derive_key(password, salt)
    fern = Fernet(key)

    zip_bytes   = zip_path.read_bytes()
    enc_zip     = fern.encrypt(zip_bytes)
    enc_path.write_bytes(enc_zip)

    # Remove the intermediate plaintext ZIP immediately
    zip_path.write_bytes(b"\x00" * len(zip_bytes))   # Overwrite first
    zip_path.unlink()

    enc_size_kb = enc_path.stat().st_size / 1024
    print(f"  [OK] Encrypted backup -> {enc_path.name}  ({enc_size_kb:.1f} KB)")

    # --- Step C: Prune old backups (keep last 7) ---
    _prune_old_backups(backup_dir, keep=7)

    print(f"\n  Backup complete. Location: {backup_dir}")


def _prune_old_backups(backup_dir: Path, keep: int = 7) -> None:
    """Deletes encrypted backup archives beyond the most recent N."""
    archives = sorted(backup_dir.glob("gtm_backup_*.zip.enc"), reverse=True)
    to_delete = archives[keep:]
    if to_delete:
        print(f"\n  Pruning {len(to_delete)} old backup(s) (keeping latest {keep}):")
        for old in to_delete:
            old.unlink()
            print(f"    - Deleted: {old.name}")


# ==================================================================
# MAIN EXECUTION BLOCK
# ==================================================================

def main():
    print("=" * 60)
    print("  Razorpay GTM -- Data Security Utility")
    print(f"  Run time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    # ------------------------------------------------------------------
    # STEP 1: PII Scan (always runs first, read-only, no password needed)
    # ------------------------------------------------------------------
    findings = scan_for_pii()

    if findings:
        print("\n  [!] PII detected. Review pii_scan_report.txt before encrypting.")
        print("      Edit/redact flagged entries manually, then re-run this script.")
        answer = input("\n  Continue to encryption anyway? [y/N]: ").strip().lower()
        if answer != "y":
            print("  Exiting. No files were encrypted.")
            return

    # ------------------------------------------------------------------
    # STEP 2 & 3: Encrypt + Backup (requires master password)
    # ------------------------------------------------------------------
    print("\n" + "-" * 60)
    print("  Enter your master password to encrypt and back up files.")
    print("  (Input is hidden -- nothing will appear as you type)")
    print("-" * 60)

    # Read password securely -- never echoed to terminal
    # TIP: To avoid typing it each run, set the env variable:
    #        $Env:GTM_MASTER_PASS = "your_password"
    #      Then this line auto-reads it silently:
    password = os.environ.get("GTM_MASTER_PASS") or getpass.getpass("  Password: ")

    if not password:
        print("  [ERROR] No password provided. Exiting.")
        return

    # Confirm password on first run (no salt file yet = first time)
    if not KEY_SALT_FILE.exists():
        confirm = os.environ.get("GTM_MASTER_PASS") or getpass.getpass("  Confirm password: ")
        if password != confirm:
            print("  [ERROR] Passwords do not match. Exiting.")
            return

    # Specify your backup destination (change this path as needed)
    backup_destination = BACKUP_DIR   # Default: ./secure_backups/
    # Example custom path:
    # backup_destination = Path("D:/Backups/razorpay_tracker")

    encrypt_data_folder(password, DATA_DIR)
    create_secure_backup(password, DATA_DIR, backup_destination)

    print("\n" + "=" * 60)
    print("  All done. [COMPLETE]")
    print("  Files encrypted, backup created.")
    print(f"  Backup location: {backup_destination}")
    print("=" * 60)


if __name__ == "__main__":
    main()
