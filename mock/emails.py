"""Receipt emails with no attachment, saved as .eml the way the Apps Script saves them."""
from __future__ import annotations

from email.message import EmailMessage
from email.policy import SMTP


def eml(path, *, sender, subject, date, text=None, html=None, msg_id):
    m = EmailMessage()
    m["From"] = sender
    m["To"] = "accounts@fernhill-analytics.example"
    m["Date"] = date
    m["Subject"] = subject
    m["Message-ID"] = f"<{msg_id}@mock.example>"
    m.set_content(text or "This email is best viewed in HTML.")
    if html:
        m.add_alternative(html, subtype="html")
        m.set_boundary("=====mock-" + msg_id)  # fixed, so the bytes are the same every time
    path.write_bytes(m.as_bytes(policy=SMTP))
