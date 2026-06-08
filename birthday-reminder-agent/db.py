import os
from supabase import create_client, Client
from datetime import date

# Read credentials from environment (set in GitHub Secrets / Streamlit Secrets)
SUPABASE_URL = os.environ.get('SUPABASE_URL')
SUPABASE_KEY = os.environ.get('SUPABASE_KEY')


def get_client() -> Client:
    """Create and return a Supabase client."""
    return create_client(SUPABASE_URL, SUPABASE_KEY)


def upsert_employees(employees: list):
    """
    Save a list of employee records to the 'employees' table.
    Uses upsert (insert or update) based on (name, recipient_email).
    Deletes old records for this recipient first so the table stays fresh.
    """
    if not employees:
        return

    supabase = get_client()
    recipient_email = employees[0]['recipient_email']

    # Clear old records for this user so re-uploads are clean
    supabase.table('employees').delete().eq(
        'recipient_email', recipient_email
    ).execute()

    # Insert the new records
    supabase.table('employees').insert(employees).execute()


def get_employees_for_today(month_day: str):
    """
    Fetch all employees whose birthday month-day matches today.
    month_day format: "MM-DD" e.g. "03-15"
    """
    supabase = get_client()
    result = supabase.table('employees').select('*').eq(
        'dob_month_day', month_day
    ).execute()
    return result.data


def get_employees_for_tomorrow(month_day: str):
    """
    Fetch all employees whose birthday month-day matches tomorrow.
    """
    supabase = get_client()
    result = supabase.table('employees').select('*').eq(
        'dob_month_day', month_day
    ).execute()
    return result.data


def has_email_been_sent(employee_name: str, dob_month_day: str,
                         email_type: str, sent_date: str,
                         recipient_email: str) -> bool:
    """
    Check if an email was already sent for this employee today.
    This prevents duplicate emails if the job runs more than once.

    email_type is either 'birthday_today' or 'birthday_tomorrow'
    sent_date is today's date as a string: "YYYY-MM-DD"
    """
    supabase = get_client()
    result = supabase.table('email_logs').select('id').eq(
        'employee_name', employee_name
    ).eq(
        'dob_month_day', dob_month_day
    ).eq(
        'email_type', email_type
    ).eq(
        'sent_date', sent_date
    ).eq(
        'recipient_email', recipient_email
    ).execute()
    return len(result.data) > 0


def log_email(employee_name: str, dob_month_day: str,
              email_type: str, recipient_email: str,
              sent_date: str, status: str):
    """
    Record that an email was sent (or failed) in the email_logs table.
    """
    supabase = get_client()
    supabase.table('email_logs').insert({
        'employee_name': employee_name,
        'dob_month_day': dob_month_day,
        'email_type': email_type,
        'recipient_email': recipient_email,
        'sent_date': sent_date,
        'status': status
    }).execute()