from pathlib import Path
from uuid import uuid4
from datetime import datetime
import zipfile
import re

import pandas as pd
import fitz  # PyMuPDF

from fastapi import HTTPException

from app.database import SessionLocal
from app.models import Shipment, Document

from app.services.invoice_extractor import extract_invoice_fields
from app.services.packing_extractor import extract_packing_fields
from app.services.mawb_extractor import extract_mawb_fields


def extract_mawb_from_filename(filename: str):
    match = re.search(r"\b\d{3}[-\s]?\d{8}\b", filename)

    if not match:
        return None

    mawb = match.group(0)
    mawb = mawb.replace(" ", "-")

    if "-" not in mawb:
        mawb = mawb[:3] + "-" + mawb[3:]

    return mawb


def process_shipment_zip(zip_path: Path, extracted_folder: Path, shipment_id: str):
    extracted_folder.mkdir(exist_ok=True)

    try:
        safe_extract_zip(zip_path, extracted_folder)
    except zipfile.BadZipFile:
        raise HTTPException(status_code=400, detail="Invalid ZIP file.")

    documents = []
    shipment_data = {}

    for path in extracted_folder.rglob("*"):
        if not path.is_file():
            continue

        if not path.suffix:
            continue

        if path.name.lower() in ["desktop.ini", ".ds_store"]:
            continue

        doc_type = detect_document_type(path)
        extracted_text = extract_text(path)

        if doc_type == "commercial_invoice":
            invoice_data = extract_invoice_fields(extracted_text)
            shipment_data.update(invoice_data)

        if doc_type == "packing_list":
            packing_data = extract_packing_fields(extracted_text)
            shipment_data.update(packing_data)

        if doc_type == "air_waybill_or_pdf":
            mawb_data = extract_mawb_fields(extracted_text)
            shipment_data.update(mawb_data)

            if not shipment_data.get("mawb"):
                filename_mawb = extract_mawb_from_filename(path.name)

                if filename_mawb:
                    shipment_data["mawb"] = filename_mawb

        documents.append({
            "filename": path.name,
            "path": str(path),
            "document_type": doc_type,
            "text_preview": extracted_text[:1000],
        })

    if not shipment_data.get("mawb"):
        filename_mawb = extract_mawb_from_filename(zip_path.name)

        if filename_mawb:
            shipment_data["mawb"] = filename_mawb

    db = SessionLocal()

    try:
        existing = None

        if shipment_data.get("mawb"):
            existing = (
                db.query(Shipment)
                .filter(Shipment.mawb == shipment_data.get("mawb"))
                .first()
            )

        if existing:
            return {
                "message": "Shipment already exists",
                "mawb": existing.mawb,
                "shipment_id": existing.id,
                "duplicate": True,
            }

        shipment_record = Shipment(
            id=shipment_id,
            mawb=shipment_data.get("mawb"),
            invoice_number=shipment_data.get("invoice_number"),
            invoice_date=shipment_data.get("invoice_date"),
            shipper=shipment_data.get("shipper"),
            consignee=shipment_data.get("consignee"),
            departure_airport=shipment_data.get("departure_airport"),
            total_value=shipment_data.get("total_value"),
            total_quantity=shipment_data.get("total_quantity"),
            total_cartons=shipment_data.get("total_cartons"),
            net_weight=shipment_data.get("net_weight"),
            gross_weight=shipment_data.get("gross_weight"),
            customs_status="Pending",
            customs_status_source="System",
            customs_status_updated_at=datetime.utcnow(),
        )

        db.add(shipment_record)

        for doc in documents:
            document_record = Document(
                id=str(uuid4()),
                shipment_id=shipment_id,
                filename=doc["filename"],
                document_type=doc["document_type"],
                file_path=doc["path"],
            )

            db.add(document_record)

        db.commit()

    finally:
        db.close()

    return {
        "shipment_id": shipment_id,
        "documents_found": len(documents),
        "shipment_data": shipment_data,
        "documents": documents,
        "duplicate": False,
    }


def safe_extract_zip(zip_path: Path, extract_to: Path):
    with zipfile.ZipFile(zip_path, "r") as zip_ref:
        for member in zip_ref.namelist():
            member_path = extract_to / member

            if not str(member_path.resolve()).startswith(str(extract_to.resolve())):
                raise HTTPException(status_code=400, detail="Unsafe ZIP file.")

        zip_ref.extractall(extract_to)


def detect_document_type(path: Path) -> str:
    name = path.name.lower()

    if "invoice" in name or "inv" in name:
        return "commercial_invoice"

    if "packing" in name or "pack" in name or "pl" in name:
        return "packing_list"

    if path.suffix.lower() == ".pdf":
        return "air_waybill_or_pdf"

    if path.suffix.lower() in [".xlsx", ".xls"]:
        return "excel_document"

    return "unknown"


def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()

    try:
        if suffix in [".xlsx", ".xls"]:
            return extract_excel_text(path)

        if suffix == ".pdf":
            return extract_pdf_text(path)

        return ""

    except Exception as e:
        return f"Could not extract text: {str(e)}"


def extract_excel_text(path: Path) -> str:
    sheets = pd.read_excel(path, sheet_name=None, header=None)
    output = []

    for sheet_name, df in sheets.items():
        output.append(f"--- Sheet: {sheet_name} ---")
        output.append(df.to_string(index=False))

    return "\n".join(output)


def extract_pdf_text(path: Path) -> str:
    doc = fitz.open(path)
    output = []

    for page in doc:
        output.append(page.get_text())

    return "\n".join(output)