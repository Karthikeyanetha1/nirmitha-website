"""Optional enquiry notification email. Never blocks or fails an enquiry."""
import logging
import smtplib
import threading
from email.message import EmailMessage

import db
import site_data

log = logging.getLogger("nirmitha.mail")


def configured():
    e = site_data.EMAIL_SETTINGS
    return bool(e["host"] and e["notify_to"])


def _clean(v):
    return " ".join(str(v or "").split())


def _send(enquiry_id, fields):
    e = site_data.EMAIL_SETTINGS
    try:
        msg = EmailMessage()
        msg["Subject"] = "New website enquiry"  # fixed subject: no user text in headers
        msg["From"] = e["sender"] or e["user"] or e["notify_to"]
        msg["To"] = e["notify_to"]
        lines = [f"{label}: {_clean(fields.get(key)) or '(not given)'}" for key, label in (
            ("name", "Full name"), ("phone", "Phone"), ("email", "Email"),
            ("service", "Service required"), ("location", "Project location"), ("property_type", "Property type"))]
        msg.set_content("A new enquiry was submitted on the website.\n\n" + "\n".join(lines) +
                        "\n\nOpen the owner dashboard to view and update it.")
        with smtplib.SMTP(e["host"], e["port"], timeout=15) as s:
            if e["port"] != 25:
                try:
                    s.starttls()
                except smtplib.SMTPNotSupportedError:
                    pass
            if e["user"]:
                s.login(e["user"], e["password"])
            s.send_message(msg)
        with db.connect() as con:
            con.execute("UPDATE enquiries SET notified=1 WHERE id=?", (enquiry_id,))
    except Exception:  # the enquiry is already saved; log and carry on
        log.exception("Enquiry %s saved but notification email failed", enquiry_id)


def notify_async(enquiry_id, fields):
    if configured():
        threading.Thread(target=_send, args=(enquiry_id, dict(fields)), daemon=True).start()


def smtp_ready():
    """True when the website can send email at all (needed for password reset codes)."""
    e = site_data.EMAIL_SETTINGS
    return bool(e["host"] and (e["sender"] or e["user"]))


def send_reset_code(to, code):
    """Email a one-time password reset code. Fixed subject and text; the code is never logged."""
    e = site_data.EMAIL_SETTINGS
    try:
        msg = EmailMessage()
        msg["Subject"] = "Your owner area password reset code"
        msg["From"] = e["sender"] or e["user"]
        msg["To"] = to
        msg.set_content(f"Your password reset code is {code}\n\nIt works once and expires in 10 minutes.\n"
                        "If you did not ask for it, ignore this email. Your password has not changed.")
        with smtplib.SMTP(e["host"], e["port"], timeout=15) as s:
            if e["port"] != 25:
                try:
                    s.starttls()
                except smtplib.SMTPNotSupportedError:
                    pass
            if e["user"]:
                s.login(e["user"], e["password"])
            s.send_message(msg)
        return True
    except Exception:
        log.exception("Password reset email could not be sent")
        return False


def send_reset_code_async(to, code):
    threading.Thread(target=send_reset_code, args=(to, code), daemon=True).start()
