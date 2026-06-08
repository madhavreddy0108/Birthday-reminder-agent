import smtplib
import os
import json
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

# Read Brevo SMTP credentials from environment
SMTP_SERVER   = os.environ.get('BREVO_SMTP_SERVER', 'smtp-relay.brevo.com')
SMTP_PORT     = int(os.environ.get('BREVO_SMTP_PORT', '587'))
SMTP_LOGIN    = os.environ.get('BREVO_SMTP_LOGIN')
SMTP_PASSWORD = os.environ.get('BREVO_SMTP_PASSWORD')
SENDER_EMAIL  = os.environ.get('SENDER_EMAIL')


def build_details_table(details: dict) -> str:
    """
    Convert the employee's extra details (Branch, Role, etc.)
    into an HTML table for the email body.
    """
    if not details:
        return ''
    rows = ''
    for key, value in details.items():
        rows += f"""
        <tr>
          <td style="padding:6px 12px;font-weight:600;color:#555;
                     background:#f9f9f9;border:1px solid #e0e0e0;">{key}</td>
          <td style="padding:6px 12px;border:1px solid #e0e0e0;">{value}</td>
        </tr>"""
    return f'<table style="border-collapse:collapse;width:100%;margin-top:12px;">{rows}</table>'


def send_birthday_today_email(employee: dict):
    """
    Send the 'Birthday Today' email.
    Subject: [birthdays] Birthday Today: <Name>
    """
    name     = employee['name']
    to_email = employee['recipient_email']
    details  = employee.get('details', {})

    subject = f"[birthdays] Birthday Today: {name}"

    details_table = build_details_table(details)

    body_html = f"""
    <html>
    <body style="font-family:Arial,sans-serif;max-width:600px;margin:auto;padding:20px;">
      <div style="background:#fff3cd;border-left:5px solid #ffc107;
                  padding:16px;border-radius:4px;margin-bottom:20px;">
        <h2 style="margin:0;color:#856404;">
          🎂 Today is {name}'s Birthday!
        </h2>
      </div>
      <p style="font-size:16px;color:#333;">
        Don't forget to wish <strong>{name}</strong> a Happy Birthday today!
      </p>
      {details_table}
      <hr style="margin-top:30px;border:none;border-top:1px solid #eee;">
      <p style="font-size:12px;color:#999;">
        This is an automated birthday reminder. Emails are filtered with
        the <strong>[birthdays]</strong> tag so you can find them easily.
      </p>
    </body>
    </html>
    """

    _send(to_email, subject, body_html)


def send_birthday_tomorrow_email(employee: dict):
    """
    Send the 'Birthday Tomorrow' reminder email.
    Subject: [birthdays] Birthday Reminder: <Name>'s birthday is tomorrow
    """
    name     = employee['name']
    to_email = employee['recipient_email']
    details  = employee.get('details', {})

    subject = f"[birthdays] Birthday Reminder: {name}'s birthday is tomorrow"

    details_table = build_details_table(details)

    body_html = f"""
    <html>
    <body style="font-family:Arial,sans-serif;max-width:600px;margin:auto;padding:20px;">
      <div style="background:#d4edda;border-left:5px solid #28a745;
                  padding:16px;border-radius:4px;margin-bottom:20px;">
        <h2 style="margin:0;color:#155724;">
          📅 {name}'s Birthday is Tomorrow
        </h2>
      </div>
      <p style="font-size:16px;color:#333;">
        <strong>{name}</strong>'s birthday is <strong>tomorrow</strong>.
        Get ready to celebrate!
      </p>
      {details_table}
      <hr style="margin-top:30px;border:none;border-top:1px solid #eee;">
      <p style="font-size:12px;color:#999;">
        This is an automated birthday reminder. Emails are filtered with
        the <strong>[birthdays]</strong> tag so you can find them easily.
      </p>
    </body>
    </html>
    """

    _send(to_email, subject, body_html)


def _send(to_email: str, subject: str, body_html: str):
    """
    Internal function: actually connects to Brevo SMTP and sends the email.
    """
    msg = MIMEMultipart('alternative')
    msg['Subject'] = subject
    msg['From']    = SENDER_EMAIL
    msg['To']      = to_email

    msg.attach(MIMEText(body_html, 'html'))

    with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
        server.starttls()                           # encrypt the connection
        server.login(SMTP_LOGIN, SMTP_PASSWORD)     # authenticate with Brevo
        server.sendmail(SENDER_EMAIL, to_email, msg.as_string())