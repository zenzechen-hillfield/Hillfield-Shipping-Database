import base64
import re
from datetime import datetime

from app.database import SessionLocal
from app.models import Shipment
from app.services.gmail_reader import get_gmail_service


DEP_PATTERN = re.compile(
    r"(\d{3}[-\s]?\d{8})\.?\s+DEP\s+(\d{4}-\d{2}-\d{2})\s+(\d{1,2}:\d{2})",
    re.IGNORECASE,
)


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


def parse_departures(email_text: str):
    departures = []

    for match in DEP_PATTERN.finditer(email_text):
        mawb = match.group(1).replace(" ", "-")

        if "-" not in mawb:
            mawb = mawb[:3] + "-" + mawb[3:]

        date_part = match.group(2)
        time_part = match.group(3)

        departed_at = datetime.strptime(
            f"{date_part} {time_part}",
            "%Y-%m-%d %H:%M",
        )

        departures.append({
            "mawb": mawb,
            "departed_at": departed_at,
        })

    return departures


def check_gmail_for_departures():
    service = get_gmail_service()

    results = service.users().messages().list(
        userId="me",
        q='("DEP" OR "departed")',
        maxResults=50,
    ).execute()

    messages = results.get("messages", [])

    updated = []
    not_found = []

    for message in messages:
        message_id = message["id"]

        full_message = service.users().messages().get(
            userId="me",
            id=message_id,
        ).execute()

        email_text = extract_email_text(full_message.get("payload", {}))
        departures = parse_departures(email_text)

        if not departures:
            continue

        db = SessionLocal()

        try:
            for departure in departures:
                shipment = (
                    db.query(Shipment)
                    .filter(Shipment.mawb == departure["mawb"])
                    .first()
                )

                if not shipment:
                    not_found.append(departure["mawb"])
                    continue

                shipment.delivery_status = "Departed"
                shipment.delivery_status_time = departure["departed_at"]
                shipment.delivery_status_source = f"Gmail message {message_id}"
                shipment.delivery_status_updated_at = datetime.utcnow()

                updated.append({
                    "mawb": shipment.mawb,
                    "delivery_status": shipment.delivery_status,
                    "delivery_status_time": shipment.delivery_status_time,
                })

            db.commit()

        finally:
            db.close()

    return {
        "emails_checked": len(messages),
        "shipments_updated": updated,
        "shipments_not_found": not_found,
    }