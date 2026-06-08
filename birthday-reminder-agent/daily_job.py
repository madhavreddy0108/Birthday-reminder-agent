"""
daily_job.py — runs every day via GitHub Actions at 8:00 AM IST.

Steps:
1. Get today's date and tomorrow's date in India timezone (Asia/Kolkata).
2. Find all employees whose birthday is today → send "Birthday Today" emails.
3. Find all employees whose birthday is tomorrow → send "Birthday Tomorrow" emails.
4. Log every email sent to prevent duplicates.
"""

import os
import sys
import logging
from datetime import datetime, timedelta
import pytz
from db import (
    get_employees_for_today,
    get_employees_for_tomorrow,
    has_email_been_sent,
    log_email
)
from email_service import send_birthday_today_email, send_birthday_tomorrow_email

# ── Logging setup ──────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
log = logging.getLogger(__name__)

# ── Timezone ───────────────────────────────────────────────────────────────────
IST = pytz.timezone('Asia/Kolkata')


def get_ist_dates():
    """
    Return today's and tomorrow's date in IST as 'MM-DD' strings
    and today's date as 'YYYY-MM-DD' string for logging.
    """
    now_ist = datetime.now(IST)
    today = now_ist.date()
    tomorrow = today + timedelta(days=1)
    return (
        today.strftime('%m-%d'),      # e.g. "06-15"
        tomorrow.strftime('%m-%d'),   # e.g. "06-16"
        today.isoformat()             # e.g. "2024-06-15"
    )


def process_birthdays():
    today_md, tomorrow_md, today_iso = get_ist_dates()
    log.info(f"Running birthday check for IST date: {today_iso}")
    log.info(f"Today month-day: {today_md} | Tomorrow month-day: {tomorrow_md}")

    total_sent    = 0
    total_skipped = 0
    errors        = []

    # ── 1. Employees with birthday TODAY ──────────────────────────────────────
    today_birthdays = get_employees_for_today(today_md)
    log.info(f"Found {len(today_birthdays)} birthdays today.")

    for emp in today_birthdays:
        name     = emp['name']
        email    = emp['recipient_email']
        month_day = emp['dob_month_day']

        # Check if we already sent this email today (duplicate prevention)
        if has_email_been_sent(name, month_day, 'birthday_today', today_iso, email):
            log.info(f"[SKIP] Already sent birthday_today for {name}")
            total_skipped += 1
            continue

        try:
            send_birthday_today_email(emp)
            log_email(name, month_day, 'birthday_today', email, today_iso, 'sent')
            log.info(f"[SENT] birthday_today for {name} → {email}")
            total_sent += 1
        except Exception as e:
            error_msg = f"Failed to send birthday_today for {name}: {e}"
            log.error(error_msg)
            log_email(name, month_day, 'birthday_today', email, today_iso, f'failed: {e}')
            errors.append(error_msg)

    # ── 2. Employees with birthday TOMORROW ───────────────────────────────────
    tomorrow_birthdays = get_employees_for_tomorrow(tomorrow_md)
    log.info(f"Found {len(tomorrow_birthdays)} birthdays tomorrow.")

    for emp in tomorrow_birthdays:
        name      = emp['name']
        email     = emp['recipient_email']
        month_day = emp['dob_month_day']

        if has_email_been_sent(name, month_day, 'birthday_tomorrow', today_iso, email):
            log.info(f"[SKIP] Already sent birthday_tomorrow for {name}")
            total_skipped += 1
            continue

        try:
            send_birthday_tomorrow_email(emp)
            log_email(name, month_day, 'birthday_tomorrow', email, today_iso, 'sent')
            log.info(f"[SENT] birthday_tomorrow for {name} → {email}")
            total_sent += 1
        except Exception as e:
            error_msg = f"Failed to send birthday_tomorrow for {name}: {e}"
            log.error(error_msg)
            log_email(name, month_day, 'birthday_tomorrow', email, today_iso, f'failed: {e}')
            errors.append(error_msg)

    # ── Summary ───────────────────────────────────────────────────────────────
    log.info(f"Done. Sent: {total_sent} | Skipped (duplicates): {total_skipped} | Errors: {len(errors)}")
    if errors:
        for e in errors:
            log.error(e)
        sys.exit(1)  # Exit with error code so GitHub Actions shows a red status


if __name__ == '__main__':
    process_birthdays()