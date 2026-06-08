import streamlit as st
import os
from data_processor import process_uploaded_file
from db import upsert_employees

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Birthday Reminder Setup",
    page_icon="🎂",
    layout="centered"
)

# ── Inject Supabase credentials from Streamlit Secrets ───────────────────────
os.environ['SUPABASE_URL'] = st.secrets.get('SUPABASE_URL', '')
os.environ['SUPABASE_KEY'] = st.secrets.get('SUPABASE_KEY', '')

# ── UI ────────────────────────────────────────────────────────────────────────
st.title("🎂 Birthday Reminder Setup")

st.markdown("""
Welcome! This tool automatically sends you email reminders for employee birthdays.

**What to do:**
1. Download your employee list as Excel or CSV from your HR system.
2. Upload it below.
3. Enter your Gmail address.
4. Click **Save**. You will receive automatic birthday reminders every morning!
""")

# Important note about Indian date format shown clearly to the user
st.info(
    "📅 **Date Format:** Dates in your file should be in Indian format: "
    "**DD-MM-YYYY** (e.g. `15-06-1990` means 15th June 1990). "
    "This is automatically detected — you do not need to change anything."
)

st.divider()

# ── Email input ───────────────────────────────────────────────────────────────
recipient_email = st.text_input(
    "Your Gmail Address",
    placeholder="yourname@gmail.com",
    help="Birthday reminder emails will be sent to this address."
)

# ── File upload ───────────────────────────────────────────────────────────────
uploaded_file = st.file_uploader(
    "Upload Employee Excel or CSV File",
    type=['xlsx', 'xls', 'csv'],
    help=(
        "Your file must have a Name column and a Date of Birth column. "
        "Column names like 'DOB', 'Date of Birth', 'Employee Name', 'Name' "
        "are all recognized automatically."
    )
)

# ── File preview ──────────────────────────────────────────────────────────────
if uploaded_file:
    import pandas as pd
    st.subheader("📋 Preview (first 5 rows of your file)")
    try:
        if uploaded_file.name.lower().endswith('.csv'):
            preview_df = pd.read_csv(uploaded_file)
        else:
            # dtype=str so Excel dates show as-is (DD-MM-YYYY not converted)
            preview_df = pd.read_excel(uploaded_file, dtype=str)

        st.dataframe(preview_df.head(5), use_container_width=True)
        uploaded_file.seek(0)  # reset file pointer so Save can read it again

        # Show detected columns to the user
        cols = list(preview_df.columns)
        st.caption(f"Columns detected in your file: **{', '.join(cols)}**")
    except Exception as e:
        st.error(f"Could not preview file: {e}")
        uploaded_file.seek(0)

# ── Save button ───────────────────────────────────────────────────────────────
if st.button("💾 Save Employee Data", type="primary"):
    if not recipient_email or '@' not in recipient_email:
        st.error("❌ Please enter a valid Gmail address.")
    elif not uploaded_file:
        st.error("❌ Please upload an employee file first.")
    else:
        with st.spinner("Reading your file and saving employee data..."):
            try:
                employees, skipped, warnings = process_uploaded_file(
                    uploaded_file, recipient_email
                )

                if not employees:
                    st.error(
                        "❌ No valid employee records were found in your file. "
                        "Please make sure the file has a Name column and a "
                        "Date of Birth column (in DD-MM-YYYY format)."
                    )
                else:
                    upsert_employees(employees)

                    st.success(
                        f"✅ {len(employees)} employees saved successfully! "
                        f"Birthday reminders will be sent to **{recipient_email}** "
                        f"every morning at 8:00 AM India time."
                    )
                    st.balloons()

                    # Show rows that could not be parsed
                    if warnings:
                        st.warning(
                            f"⚠️ {len(skipped)} employees were skipped because "
                            f"their date of birth could not be read:"
                        )
                        for w in warnings:
                            st.caption(f"• {w}")

            except ValueError as e:
                st.error(f"❌ File Error:\n\n{e}")
            except Exception as e:
                st.error(f"❌ Something went wrong: {e}")
                st.caption(
                    "Please check that your file is not password-protected "
                    "and try again."
                )

# ── How it works footer ───────────────────────────────────────────────────────
st.divider()
st.markdown("""
### How birthday reminders work
- You receive an email **one day before** each employee's birthday.
- You receive an email **on the day of** each employee's birthday.
- All emails have **[birthdays]** in the subject line — set up a Gmail filter to
  organize them into a label automatically.
- The system runs every morning at **8:00 AM India time** automatically.
- Re-uploading a new file will **replace** all previous employee records.
""")

# ── Accepted date format examples ─────────────────────────────────────────────
with st.expander("📅 Accepted date formats in your file"):
    st.markdown("""
    All of these formats are automatically recognized:

    | Format | Example |
    |---|---|
    | DD-MM-YYYY *(most common in India)* | `15-06-1990` |
    | DD/MM/YYYY | `15/06/1990` |
    | DD.MM.YYYY | `15.06.1990` |
    | DD-MMM-YYYY | `15-Jun-1990` |
    | DD Month YYYY | `15 June 1990` |
    | DD-MM-YY | `15-06-90` |

    **Important:** `15-06-1990` means **15th June 1990**, not 6th January.
    The system always reads dates as Day first, then Month, then Year — exactly
    as dates are written in India.
    """)