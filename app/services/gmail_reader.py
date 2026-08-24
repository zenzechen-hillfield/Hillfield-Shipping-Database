from pathlib import Path
from uuid import uuid4
from datetime import datetime
import base64
import hashlib
import json
import os

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.auth.transport.requests import Request

from app.database import SessionLocal
from app.models import EmailImport
from app.services.shipment_processor import process_shipment_zip


SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]

BASE_DIR = Path(__file__).resolve().parent.parent.parent

CREDENTIALS_PATH = BASE_DIR / "credentials.json"
TOKEN_PATH = BASE_DIR / "token.json"

EMAIL_IMPORT_DIR = BASE_DIR / "uploads" / "email_imports"
EMAIL_IMPORT_DIR.mkdir(parents=True, exist_ok=True)


def load_client_config():
    credentials_json = os.getenv("GOOGLE_CREDENTIALS_JSON")

    if credentials_json:
        return json.loads(credentials_json)

    if CREDENTIALS_PATH.exists():
        with open(CREDENTIALS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)

    raise RuntimeError(
        "Google credentials are missing. "
        "Set GOOGLE_CREDENTIALS_JSON on Render."
    )


def load_google_token():
    token_json = os.getenv("GOOGLE_TOKEN_JSON")

    if token_json:
        return Credentials.from_authorized_user_info(
            json.loads(token_json),
            SCOPES,
        )

    if TOKEN_PATH.exists():
        return Credentials.from_authorized_user_file(
            str(TOKEN_PATH),
            SCOPES,
        )

    return None


def get_gmail_service():
    creds = load_google_token()

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())

    if creds and creds.valid:
        return build(
            "gmail",
            "v1",
            credentials=creds,
        )

    # On Render we cannot open a browser for OAuth.
    if os.getenv("RENDER"):
        raise RuntimeError(
            "Gmail token is missing or invalid on Render. "
            "Check GOOGLE_TOKEN_JSON."
        )

    # Local development only
    client_config = load_client_config()

    flow = InstalledAppFlow.from_client_config(
        client_config,
        SCOPES,
    )

    creds = flow.run_local_server(port=0)

    TOKEN_PATH.write_text(
        creds.to_json(),
        encoding="utf-8",
    )

    return build(
        "gmail",
        "v1",
        credentials=creds,
    )


def already_processed(
    message_id: str,
    filename: str,
    attachment_hash: str,
) -> bool:
    db = SessionLocal()

    try:
        existing_import = (
            db.query(EmailImport)
            .filter(
                (EmailImport.attachment_hash == attachment_hash)
                | (
                    (EmailImport.gmail_message_id == message_id)
                    & (EmailImport.attachment_filename == filename)
                )
            )
            .first()
        )

        return existing_import is not None

    finally:
        db.close()


def record_email_import(
    message_id: str,
    filename: str,
    attachment_hash: str,
    shipment_id: str,
):
    db = SessionLocal()

    try:
        email_import = EmailImport(
            id=str(uuid4()),
            gmail_message_id=message_id,
            attachment_filename=filename,
            attachment_hash=attachment_hash,
            shipment_id=shipment_id,
            processed_at=datetime.utcnow(),
        )

        db.add(email_import)
        db.commit()

    finally:
        db.close()


def get_zip_messages(
    service,
    query: str,
    max_pages: int = 10,
):
    all_messages = []
    page_token = None
    pages_checked = 0

    while pages_checked < max_pages:
        results = (
            service.users()
            .messages()
            .list(
                userId="me",
                q=query,
                maxResults=100,
                pageToken=page_token,
            )
            .execute()
        )

        all_messages.extend(
            results.get("messages", [])
        )

        page_token = results.get("nextPageToken")

        if not page_token:
            break

        pages_checked += 1

    return all_messages


def process_gmail_messages(
    query: str,
    mark_as_read: bool = True,
):
    service = get_gmail_service()

    messages = get_zip_messages(
        service=service,
        query=query,
        max_pages=10,
    )

    processed = []
    skipped = []

    for message in messages:
        message_id = message["id"]

        full_message = (
            service.users()
            .messages()
            .get(
                userId="me",
                id=message_id,
            )
            .execute()
        )

        parts = (
            full_message
            .get("payload", {})
            .get("parts", [])
        )

        for part in parts:
            filename = part.get("filename")

            if not filename:
                continue

            if not filename.lower().endswith(".zip"):
                continue

            attachment_id = (
                part
                .get("body", {})
                .get("attachmentId")
            )

            if not attachment_id:
                skipped.append({
                    "email_message_id": message_id,
                    "uploaded_file": filename,
                    "reason": "No attachment ID found",
                })

                continue

            attachment = (
                service.users()
                .messages()
                .attachments()
                .get(
                    userId="me",
                    messageId=message_id,
                    id=attachment_id,
                )
                .execute()
            )

            file_data = base64.urlsafe_b64decode(
                attachment["data"].encode("UTF-8")
            )

            attachment_hash = hashlib.sha256(
                file_data
            ).hexdigest()

            if already_processed(
                message_id,
                filename,
                attachment_hash,
            ):
                skipped.append({
                    "email_message_id": message_id,
                    "uploaded_file": filename,
                    "attachment_hash": attachment_hash,
                    "reason": "Already processed",
                })

                continue

            shipment_id = str(uuid4())

            shipment_folder = (
                EMAIL_IMPORT_DIR / shipment_id
            )

            shipment_folder.mkdir(
                parents=True,
                exist_ok=True,
            )

            zip_path = shipment_folder / filename

            with open(zip_path, "wb") as f:
                f.write(file_data)

            extracted_folder = (
                shipment_folder / "extracted"
            )

            result = process_shipment_zip(
                zip_path=zip_path,
                extracted_folder=extracted_folder,
                shipment_id=shipment_id,
            )

            result["email_message_id"] = message_id
            result["uploaded_file"] = filename
            result["attachment_hash"] = attachment_hash

            processed.append(result)

            record_email_import(
                message_id=message_id,
                filename=filename,
                attachment_hash=attachment_hash,
                shipment_id=result.get(
                    "shipment_id",
                    shipment_id,
                ),
            )

        if mark_as_read:
            (
                service.users()
                .messages()
                .modify(
                    userId="me",
                    id=message_id,
                    body={
                        "removeLabelIds": ["UNREAD"]
                    },
                )
                .execute()
            )

    return {
        "emails_found": len(messages),
        "shipments_processed": processed,
        "shipments_skipped": skipped,
    }


def check_gmail_for_shipments():
    return process_gmail_messages(
        query="is:unread has:attachment filename:zip",
        mark_as_read=True,
    )


def check_all_gmail_for_shipments():
    return process_gmail_messages(
        query="has:attachment filename:zip",
        mark_as_read=False,
    )