import json
import os
from datetime import datetime

SENT_EMAILS_PATH = "./data/sent_emails.json"


def send_email(to: str, subject: str, body: str) -> dict:
    """
    Mock email sender — saves emails to a local JSON file.
    Visually shows judges that comms were sent without needing real SMTP.
    """
    emails = []
    if os.path.exists(SENT_EMAILS_PATH):
        with open(SENT_EMAILS_PATH, "r") as f:
            emails = json.load(f)

    email_record = {
        "to":         to,
        "subject":    subject,
        "body":       body,
        "sent_at":    datetime.now().isoformat(),
        "status":     "delivered"
    }
    emails.append(email_record)

    with open(SENT_EMAILS_PATH, "w") as f:
        json.dump(emails, f, indent=2)

    print(f"      [MOCK EMAIL] Sent to {to}: {subject}")
    return {"success": True, "recipient": to}


def send_bulk_emails(recipients: list, subject: str, body: str) -> dict:
    """Send to multiple recipients. Returns delivery report."""
    delivered = []
    failed = []

    for recipient in recipients:
        result = send_email(recipient, subject, body)
        if result["success"]:
            delivered.append(recipient)
        else:
            failed.append(recipient)

    return {
        "delivered": delivered,
        "failed":    failed,
        "total":     len(recipients)
    }