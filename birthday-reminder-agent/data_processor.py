import pandas as pd
from dateutil import parser as date_parser
from datetime import datetime
import re

# All column name variations we look for (lowercase for matching)
DOB_COLUMNS = [
    'dob', 'date of birth', 'birth date', 'birthday',
    'date_of_birth', 'birth_date', 'dateofbirth', 'birthdate',
    'dob (dd-mm-yyyy)', 'dob(dd-mm-yyyy)', 'birth day'
]

NAME_COLUMNS = [
    'name', 'employee name', 'emp name', 'full name',
    'employee_name', 'emp_name', 'fullname', 'staff name',
    'staff_name', 'employee', 'emp'
]

# Indian date formats to try, in order of likelihood
# dayfirst=True handles DD-MM-YYYY, DD/MM/YYYY, DD.MM.YYYY
INDIAN_DATE_FORMATS = [
    '%d-%m-%Y',    # 15-06-1990  ← most common in Indian HR sheets
    '%d/%m/%Y',    # 15/06/1990
    '%d.%m.%Y',    # 15.06.1990
    '%d-%m-%y',    # 15-06-90   (2-digit year)
    '%d/%m/%y',    # 15/06/90
    '%d-%b-%Y',    # 15-Jun-1990
    '%d %b %Y',    # 15 Jun 1990
    '%d-%B-%Y',    # 15-June-1990
    '%d %B %Y',    # 15 June 1990
    '%d-%b-%y',    # 15-Jun-90
    '%d/%b/%Y',    # 15/Jun/1990
]


def normalize_col(col):
    """Lowercase and strip a column name for matching."""
    return str(col).strip().lower()


def find_column(df, candidates):
    """
    Look through the dataframe columns and find the first one
    that matches any name in the candidates list.
    """
    for col in df.columns:
        if normalize_col(col) in candidates:
            return col
    return None


def parse_dob(value):
    """
    Parse a date of birth from any Indian or common date format.

    Strategy:
    1. First try all known Indian explicit formats (DD-MM-YYYY etc.)
       This is fast and unambiguous — no guessing.
    2. If none match, fall back to dateutil with dayfirst=True
       which handles edge cases and text-style dates.
    3. Return a date object, or None if all parsing fails.

    Why explicit formats first:
    - dateutil with dayfirst=True still guesses on ambiguous dates
      like "01-02-1990" — is it Jan 2 or Feb 1?
    - With explicit strptime formats, "01-02-1990" is always Feb 1
      because we define the format ourselves. No ambiguity.
    """
    if pd.isna(value) or str(value).strip() in ('', 'nan', 'NaT', 'NaN'):
        return None

    raw = str(value).strip()

    # Handle Excel serial date numbers (e.g. 32874 = a date stored as integer)
    # Excel counts days from 1900-01-01
    if re.match(r'^\d{5}$', raw):
        try:
            from datetime import date, timedelta
            excel_epoch = date(1899, 12, 30)
            return excel_epoch + timedelta(days=int(raw))
        except Exception:
            pass

    # Try each explicit Indian format first (unambiguous)
    for fmt in INDIAN_DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue

    # Fall back to dateutil with dayfirst=True for anything else
    # (e.g. "15th June 1990", "June 15, 1990", pandas Timestamp strings)
    try:
        return date_parser.parse(raw, dayfirst=True).date()
    except Exception:
        return None


def normalize_dob_month_day(dob_date):
    """
    From a date object, return the 'MM-DD' string used for birthday matching.
    e.g. date(1990, 6, 15) → '06-15'
    """
    return dob_date.strftime('%m-%d')


def process_uploaded_file(uploaded_file, recipient_email):
    """
    Main function: reads the uploaded Excel or CSV file,
    finds the name and DOB columns, and returns a list of
    employee records ready to be saved to the database.

    Returns:
        employees  - list of dicts ready for Supabase insert
        skipped    - list of employee names whose DOB could not be parsed
        warnings   - list of human-readable warning strings
    """
    # ── Step 1: Read the file ────────────────────────────────────────────────
    filename = uploaded_file.name.lower()
    try:
        if filename.endswith('.csv'):
            df = pd.read_csv(uploaded_file)
        else:
            # dtype=str prevents pandas from auto-converting dates
            # which would destroy the original DD-MM-YYYY format
            df = pd.read_excel(uploaded_file, dtype=str)
    except Exception as e:
        raise ValueError(f"Could not read the file: {e}")

    # ── Step 2: Clean up ─────────────────────────────────────────────────────
    df = df.dropna(how='all')          # remove completely empty rows
    df.columns = [str(c).strip() for c in df.columns]  # clean column names

    # ── Step 3: Find name column ─────────────────────────────────────────────
    name_col = find_column(df, NAME_COLUMNS)
    if not name_col:
        # Show the user what columns we found so they can fix the header
        found_cols = ', '.join(df.columns.tolist())
        raise ValueError(
            f"Could not find a Name column in your file.\n"
            f"Columns found: {found_cols}\n"
            f"Please rename the name column to one of: "
            f"Name, Employee Name, Emp Name, Full Name"
        )

    # ── Step 4: Find DOB column ──────────────────────────────────────────────
    dob_col = find_column(df, DOB_COLUMNS)
    if not dob_col:
        found_cols = ', '.join(df.columns.tolist())
        raise ValueError(
            f"Could not find a Date of Birth column in your file.\n"
            f"Columns found: {found_cols}\n"
            f"Please rename the DOB column to one of: "
            f"DOB, Date of Birth, Birth Date, Birthday"
        )

    # ── Step 5: Build employee records ───────────────────────────────────────
    employees = []
    skipped   = []
    warnings  = []

    for idx, row in df.iterrows():
        # Get name
        name_raw = row[name_col]
        name = str(name_raw).strip() if not pd.isna(name_raw) else ''
        if not name or name.lower() in ('nan', 'none', ''):
            continue  # completely skip nameless rows silently

        # Get and parse DOB
        dob_raw = row[dob_col]
        dob = parse_dob(dob_raw)

        if dob is None:
            skipped.append(name)
            warnings.append(
                f"Row {idx + 2}: '{name}' — could not parse date '{dob_raw}'. "
                f"Expected format: DD-MM-YYYY (e.g. 15-06-1990)"
            )
            continue

        # Collect all other columns into details dict
        details = {}
        for col in df.columns:
            if col == name_col or col == dob_col:
                continue
            val = row[col]
            if not pd.isna(val) and str(val).strip() not in ('', 'nan', 'None'):
                details[col.strip()] = str(val).strip()

        employees.append({
            'name':            name,
            'dob':             dob.isoformat(),            # "1990-06-15"
            'dob_month_day':   normalize_dob_month_day(dob),  # "06-15"
            'details':         details,
            'recipient_email': recipient_email
        })

    return employees, skipped, warnings