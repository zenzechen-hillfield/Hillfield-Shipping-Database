import base64
import re
from datetime import datetime

from app.database import SessionLocal
from app.models import Shipment
from app.services.gmail_reader import get_gmail_service


MAWB_PATTERN = re.compile(r"\b\d{3}[-\s]?\d{8}\b")

HELD_KEYWORDS = [
    "held by customs",
    "customs hold",
    "held in customs",
    "customs inspection",
    "customs exam",
    "customs detained",
    "detained by customs",
    "hold by customs",
]

RELEASED_KEYWORDS = [
    "released by customs",
    "customs released",
    "customs cleared",
    "cleared customs",
    "passed customs",
    "customs passed",
]


def decode_body(data: str) -> str:
    if not data:
        return ""

    decoded = base64.urlsafe_b64decode(data.encode("UTF-8"))
    return decoded.decode("utf-8", errors="ignore")


def extract_email_text(payload):
    text_parts = []

    if "body" in payload and payload["body"].get("data"):
        text_parts.append(decode_body(payload["body"]["data"]))

    for part in payload.get("parts", []):
        text_parts.append(extract_email_text(part))

    return "\n".join(text_parts)


def normalize_mawb(raw_mawb: str):
    mawb = raw_mawb.replace(" ", "-")

    if "-" not in mawb:
        mawb = mawb[:3] + "-" + mawb[3:]

    return mawb


def detect_customs_status(email_text: str):
    lower_text = email_text.lower()

    for phrase in HELD_KEYWORDS:
        if phrase in lower_text:
            return "Held"

    for phrase in RELEASED_KEYWORDS:
        if phrase in lower_text:
            return "Released"

    return None


def extract_mawbs(email_text: str):
    found = MAWB_PATTERN.findall(email_text)
    return list(set(normalize_mawb(mawb) for mawb in found))


def check_gmail_for_customs_status():
    service = get_gmail_service()

    results = service.users().messages().list(
        userId="me",
        q='("customs" OR "held" OR "released" OR "cleared")',
        maxResults=50,
    ).execute()

    messages = results.get("messages", [])

    updated = []
    not_found = []
    no_status_found = []

    for message in messages:
        message_id = message["id"]

        full_message = service.users().messages().get(
            userId="me",
            id=message_id,
        ).execute()

        email_text = extract_email_text(full_message.get("payload", {}))

        status = detect_customs_status(email_text)
        mawbs = extract_mawbs(email_text)

        if not status:
            no_status_found.append(message_id)
            continue

        db = SessionLocal()

        try:
            for mawb in mawbs:
                shipment = (
                    db.query(Shipment)
                    .filter(Shipment.mawb == mawb)
                    .first()
                )

                if not shipment:
                    not_found.append(mawb)
                    continue

                shipment.customs_status = status
                shipment.customs_status_source = f"Gmail message {message_id}"
                shipment.customs_status_updated_at = datetime.utcnow()

                updated.append({
                    "mawb": shipment.mawb,
                    "customs_status": shipment.customs_status,
                })

            db.commit()

        finally:
            db.close()

    return {
        "emails_checked": len(messages),
        "shipments_updated": updated,
        "shipments_not_found": not_found,
        "emails_with_no_status_found": no_status_found,
    }