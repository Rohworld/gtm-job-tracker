"""
============================================================
  GTM Job Change Tracker -- Razorpay LinkedIn Monitor
============================================================
  Author  : Your Name
  Created : 2026-07-14
  Purpose : Track new Razorpay job postings on LinkedIn
            by comparing today's listing against a saved
            historical snapshot.

  HOW TO RUN:
  -----------
  1. On first run, this script will:
       - Load the hardcoded CURRENT_JOBS list below
       - Save it to  razorpay_jobs_history.json  (the baseline)
       - Report 0 new jobs (nothing to compare against yet)

  2. On subsequent runs (e.g. tomorrow), replace the
     CURRENT_JOBS list with the freshly scraped listings,
     then run:
           python job_tracker_system.py

  3. The script will:
       - Load the saved history from razorpay_jobs_history.json
       - Find jobs that are NEW (not in history)
       - Print a summary to the terminal
       - Save new jobs to  daily_new_jobs.json
       - Update  razorpay_jobs_history.json  with today's full list
============================================================
"""

import json
import os
from datetime import datetime

# ------------------------------------------------------------------
# CONFIGURATION
# ------------------------------------------------------------------

HISTORY_FILE    = "razorpay_jobs_history.json"   # Saved baseline
NEW_JOBS_FILE   = "daily_new_jobs.json"           # Output: only new roles (JSON)
OUTREACH_FILE   = "daily_outreach_list.txt"       # Output: email-ready plain text
UNIQUE_KEY      = "job_id"                        # Field used to detect duplicates


# ------------------------------------------------------------------
# CURRENT JOB LIST  ← Replace this list on each new run
# ------------------------------------------------------------------
# Each job is a dictionary. The 'job_id' field is the unique
# identifier (LinkedIn job posting ID extracted from the URL).
# ------------------------------------------------------------------

CURRENT_JOBS = [
    {
        "job_id":   "4426476549",
        "title":    "Product Marketing Manager - AI",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-06-16",
        "url":      "https://in.linkedin.com/jobs/view/product-marketing-manager-ai-at-razorpay-4426476549"
    },
    {
        "job_id":   "4437537733",
        "title":    "Senior Associate - Learning & Development",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-07-09",
        "url":      "https://in.linkedin.com/jobs/view/senior-associate-learning-development-at-razorpay-4437537733"
    },
    {
        "job_id":   "4428457942",
        "title":    "AI Product Manager II",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-06-17",
        "url":      "https://in.linkedin.com/jobs/view/ai-product-manager-ii-at-razorpay-4428457942"
    },
    {
        "job_id":   "4433644999",
        "title":    "Regional Manager - Strategic Accounts - Offline Payment Sales",
        "location": "Pune District, Maharashtra, India",
        "posted":   "2026-06-29",
        "url":      "https://in.linkedin.com/jobs/view/razorpay-regional-manager-strategic-accounts-offline-payment-sales-anywhere-in-india-at-razorpay-4433644999"
    },
    {
        "job_id":   "4431487373",
        "title":    "Engineering Manager",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-06-24",
        "url":      "https://in.linkedin.com/jobs/view/engineering-manager-at-razorpay-4431487373"
    },
    {
        "job_id":   "4431804021",
        "title":    "Manager - Enterprise Partnership",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-06-24",
        "url":      "https://in.linkedin.com/jobs/view/manager-enterprise-partnership-at-razorpay-4431804021"
    },
    {
        "job_id":   "4437522853",
        "title":    "Product Manager - AI",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-07-09",
        "url":      "https://in.linkedin.com/jobs/view/product-manager-ai-at-razorpay-4437522853"
    },
    {
        "job_id":   "4431900008",
        "title":    "Senior Engineering Manager",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-06-30",
        "url":      "https://in.linkedin.com/jobs/view/senior-engineering-manager-at-razorpay-4431900008"
    },
    {
        "job_id":   "4440399967",
        "title":    "Junior Analyst, Risk Management",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-07-14",
        "url":      "https://in.linkedin.com/jobs/view/junior-analyst-risk-management-at-razorpay-4440399967"
    },
    {
        "job_id":   "4436054007",
        "title":    "Security Engineer",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-07-05",
        "url":      "https://in.linkedin.com/jobs/view/security-engineer-at-razorpay-4436054007"
    },
    {
        "job_id":   "4429490165",
        "title":    "Senior Associate, Learning & Development",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-06-19",
        "url":      "https://in.linkedin.com/jobs/view/senior-associate-learning-development-at-razorpay-4429490165"
    },
    {
        "job_id":   "4438533014",
        "title":    "Product Manager II",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-07-10",
        "url":      "https://in.linkedin.com/jobs/view/product-manager-ii-at-razorpay-4438533014"
    },
    {
        "job_id":   "4438528905",
        "title":    "AI Builder",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-07-10",
        "url":      "https://in.linkedin.com/jobs/view/ai-builder-at-razorpay-4438528905"
    },
    {
        "job_id":   "4432529785",
        "title":    "Solutions Architect - Banking Integrations",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-06-26",
        "url":      "https://in.linkedin.com/jobs/view/solutions-architect-banking-integrations-at-razorpay-4432529785"
    },
    {
        "job_id":   "4437517226",
        "title":    "Senior Product Manager",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-07-09",
        "url":      "https://in.linkedin.com/jobs/view/senior-product-manager-at-razorpay-4437517226"
    },
    {
        "job_id":   "4436543215",
        "title":    "Engineering Manager - Platform",
        "location": "Gurugram, Haryana, India",
        "posted":   "2026-07-04",
        "url":      "https://in.linkedin.com/jobs/view/engineering-manager-platform-at-razorpay-4436543215"
    },
    {
        "job_id":   "4413049665",
        "title":    "Senior Product Manager (Growth)",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-05-18",
        "url":      "https://in.linkedin.com/jobs/view/senior-product-manager-growth-at-razorpay-4413049665"
    },
    {
        "job_id":   "4440423547",
        "title":    "Associate Manager, Startup Accounts",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-07-14",
        "url":      "https://in.linkedin.com/jobs/view/associate-manager-startup-accounts-at-razorpay-4440423547"
    },
    {
        "job_id":   "4436860218",
        "title":    "Product Manager II (Cross Border)",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-07-06",
        "url":      "https://in.linkedin.com/jobs/view/product-manager-ii-cross-border-at-razorpay-4436860218"
    },
    {
        "job_id":   "4433799083",
        "title":    "Manager, Enterprise Partnerships",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-06-30",
        "url":      "https://in.linkedin.com/jobs/view/manager-enterprise-partnerships-at-razorpay-4433799083"
    },
    {
        "job_id":   "4438519624",
        "title":    "Full Stack Builder",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-07-10",
        "url":      "https://in.linkedin.com/jobs/view/full-stack-builder-at-razorpay-4438519624"
    },
    {
        "job_id":   "4440019247",
        "title":    "Account Manager, Banking Alliance",
        "location": "Mumbai, Maharashtra, India",
        "posted":   "2026-07-13",
        "url":      "https://in.linkedin.com/jobs/view/account-manager-banking-alliance-at-razorpay-4440019247"
    },
    {
        "job_id":   "4439948047",
        "title":    "Solutions Architect",
        "location": "Bengaluru, Karnataka, India",
        "posted":   "2026-07-13",
        "url":      "https://in.linkedin.com/jobs/view/solutions-architect-at-razorpay-4439948047"
    },
]


# ==================================================================
# FUNCTION 1: save_history
# ==================================================================

def save_history(jobs: list, filepath: str = HISTORY_FILE) -> None:
    """
    Saves the provided job list to a JSON file as the new baseline.

    This file acts as our "memory" — the next time the script runs,
    it loads this file and compares it against fresh job data to
    find what's changed.

    Args:
        jobs     : List of job dicts to save.
        filepath : Destination JSON file path (default: HISTORY_FILE).
    """
    payload = {
        "last_updated": datetime.now().isoformat(),
        "total_jobs":   len(jobs),
        "jobs":         jobs
    }

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    print(f"  [OK] History saved -> {filepath}  ({len(jobs)} jobs recorded)")


# ==================================================================
# FUNCTION 2: load_history
# ==================================================================

def load_history(filepath: str = HISTORY_FILE) -> list:
    """
    Loads the previously saved job list from the history JSON file.

    Returns an empty list if the file does not exist yet (i.e., on
    the very first run of this script).

    Args:
        filepath : Source JSON file path (default: HISTORY_FILE).

    Returns:
        List of job dicts from the last saved run, or [] if none found.
    """
    if not os.path.exists(filepath):
        print(f"  [!] No history file found at '{filepath}'. Starting fresh.")
        return []

    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)

    jobs = data.get("jobs", [])
    last_updated = data.get("last_updated", "unknown")
    print(f"  [OK] History loaded <- {filepath}  ({len(jobs)} jobs, last updated: {last_updated})")
    return jobs


# ==================================================================
# FUNCTION 3: find_new_jobs
# ==================================================================

def find_new_jobs(current_jobs: list, historical_jobs: list, key: str = UNIQUE_KEY) -> list:
    """
    Compares the current job list against the historical baseline and
    returns only the jobs that are brand new (not seen before).

    Comparison is done using the unique 'job_id' field, so even if
    a job title text changes slightly, the ID keeps it anchored.

    Args:
        current_jobs    : Today's full list of job dicts.
        historical_jobs : Previously saved job list loaded from history.
        key             : The dict field to use as a unique identifier.

    Returns:
        List of job dicts that are in current_jobs but NOT in historical_jobs.
    """
    # Build a set of all IDs we've seen before for O(1) lookup
    seen_ids = {job[key] for job in historical_jobs if key in job}

    # A job is "new" if its ID was not in our historical set
    new_jobs = [
        job for job in current_jobs
        if job.get(key) not in seen_ids
    ]

    return new_jobs


# ==================================================================
# FUNCTION 4: save_new_jobs
# ==================================================================

def save_new_jobs(
    new_jobs: list,
    filepath: str = NEW_JOBS_FILE,
    outreach_file: str = OUTREACH_FILE
) -> None:
    """
    Saves the list of newly discovered jobs to two output files:

    1. daily_new_jobs.json  — Full structured data (for pipelines/scripts).
    2. daily_outreach_list.txt — Plain-text, email-ready format (append mode).
       Each run adds a dated block so the file accumulates a log over time
       without overwriting previous entries.

    Args:
        new_jobs      : List of new job dicts to save.
        filepath      : Destination JSON file (default: NEW_JOBS_FILE).
        outreach_file : Destination TXT file (default: OUTREACH_FILE).
    """
    # ---- Part A: Write structured JSON delta ----
    payload = {
        "run_date":          datetime.now().isoformat(),
        "new_opportunities": len(new_jobs),
        "jobs":              new_jobs
    }
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    print(f"  [OK] New jobs saved  -> {filepath}  ({len(new_jobs)} new opportunities)")

    # ---- Part B: Append email-ready plain text ----
    run_date_str = datetime.now().strftime("%d %B %Y, %I:%M %p")

    lines = []
    lines.append("=" * 60)
    lines.append(f"  Razorpay -- New Job Openings")
    lines.append(f"  Tracked on: {run_date_str}")
    lines.append("=" * 60)
    lines.append("")

    if new_jobs:
        lines.append(f"Hi [Hiring Manager / Recruiter Name],")
        lines.append("")
        lines.append(
            "I noticed the following new openings at Razorpay and wanted "
            "to reach out. I would love to learn more about these roles:"
        )
        lines.append("")

        for i, job in enumerate(new_jobs, start=1):
            lines.append(f"  {i}. {job['title']}")
            lines.append(f"     Location : {job['location']}")
            lines.append(f"     Posted   : {job['posted']}")
            lines.append(f"     Link     : {job['url']}")
            lines.append("")

        lines.append("Please let me know if any of these roles could be a good fit.")
        lines.append("I am happy to share my resume or connect for a quick call.")
        lines.append("")
        lines.append("Best regards,")
        lines.append("[Your Name]")
    else:
        lines.append("  No new openings detected in this run.")

    lines.append("")
    lines.append("-" * 60)
    lines.append("")

    # 'a' mode = append so previous daily entries are preserved
    with open(outreach_file, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"  [OK] Outreach text   -> {outreach_file}  (appended)")

    # ---- Part C: Preview snippet in terminal ----
    if new_jobs:
        print("")
        print("  --- Email Preview (first 3 roles) ---")
        for job in new_jobs[:3]:
            print(f"    * {job['title']} | {job['url']}")
        if len(new_jobs) > 3:
            print(f"    ... and {len(new_jobs) - 3} more (see {outreach_file})")
        print("  -------------------------------------")


# ==================================================================
# MAIN EXECUTION BLOCK
# ==================================================================

def main():
    print("=" * 60)
    print("  Razorpay GTM Job Change Tracker")
    print(f"  Run time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    # --- Step 1: Load the saved historical baseline ---
    print("\n[1] Loading job history...")
    historical_jobs = load_history()

    # --- Step 2: Deduplicate the incoming current jobs list ---
    #     (LinkedIn sometimes surfaces the same posting twice)
    print("\n[2] Deduplicating current job list...")
    seen = set()
    unique_current_jobs = []
    for job in CURRENT_JOBS:
        jid = job.get(UNIQUE_KEY)
        if jid and jid not in seen:
            seen.add(jid)
            unique_current_jobs.append(job)

    duplicates_removed = len(CURRENT_JOBS) - len(unique_current_jobs)
    print(f"  [OK] {len(unique_current_jobs)} unique jobs  "
          f"({duplicates_removed} duplicate(s) removed)")

    # --- Step 3: Find what's new ---
    print("\n[3] Comparing against history...")
    new_jobs = find_new_jobs(unique_current_jobs, historical_jobs)

    # --- Step 4: Report results ---
    print("\n" + "=" * 60)
    print(f"  *** New Opportunities Found: {len(new_jobs)} ***")
    print("=" * 60)

    if new_jobs:
        print("\n  New roles detected:")
        for i, job in enumerate(new_jobs, start=1):
            print(f"    {i:>2}. [{job['posted']}]  {job['title']}")
            print(f"          {job['location']}")
            print(f"          {job['url']}")
    else:
        print("\n  No new roles since the last run. Check back tomorrow!")

    # --- Step 5: Save new jobs to daily output file ---
    print("\n[4] Saving new jobs...")
    save_new_jobs(new_jobs)

    # --- Step 6: Update the history file with today's full list ---
    print("\n[5] Updating history baseline...")
    save_history(unique_current_jobs)

    print("\n  Done. [COMPLETE]")
    print("=" * 60)


if __name__ == "__main__":
    main()
