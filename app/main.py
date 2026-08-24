from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
from uuid import uuid4
from datetime import datetime
import shutil

from apscheduler.schedulers.background import BackgroundScheduler

from app.services.shipment_processor import process_shipment_zip
from app.services.gmail_reader import (
    check_gmail_for_shipments,
    check_all_gmail_for_shipments,
)
from app.services.customs_email_reader import check_gmail_for_customs_status
from app.services.departure_email_reader import check_gmail_for_departures
from app.database import Base, engine, SessionLocal
from app.models import Shipment, Document


app = FastAPI(title="Shipment Processing Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://hillfield-shipping-database.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

scheduler = BackgroundScheduler()


def scheduled_gmail_check():
    try:
        shipment_result = check_gmail_for_shipments()
        departure_result = check_gmail_for_departures()
        customs_result = check_gmail_for_customs_status()

        print("Scheduled Gmail shipment check complete:", shipment_result)
        print("Scheduled Gmail departure check complete:", departure_result)
        print("Scheduled Gmail customs check complete:", customs_result)

    except Exception as e:
        print("Scheduled Gmail check failed:", str(e))

@app.on_event("startup")
def start_scheduler():
    if not scheduler.running:
        scheduler.add_job(
            scheduled_gmail_check,
            "interval",
            minutes=5,
            id="gmail_check_job",
            replace_existing=True,
        )
        scheduler.start()
        print("Gmail scheduler started. Checking every 5 minutes.")


@app.on_event("shutdown")
def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown()
        print("Gmail scheduler stopped.")


@app.get("/")
def home():
    return {"message": "Shipment backend is running"}


@app.get("/shipments")
def get_shipments():
    db = SessionLocal()
    shipments = db.query(Shipment).all()
    db.close()
    return shipments


@app.get("/shipments/mawb/{mawb}")
def get_shipment_by_mawb(mawb: str):
    db = SessionLocal()

    shipment = (
        db.query(Shipment)
        .filter(Shipment.mawb == mawb)
        .first()
    )

    db.close()

    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found")

    return shipment


@app.get("/shipments/{shipment_id}/documents")
def get_shipment_documents(shipment_id: str):
    db = SessionLocal()

    documents = (
        db.query(Document)
        .filter(Document.shipment_id == shipment_id)
        .all()
    )

    db.close()

    return documents


@app.get("/search")
def search_shipments(q: str):
    db = SessionLocal()

    results = (
        db.query(Shipment)
        .filter(Shipment.mawb.contains(q))
        .all()
    )

    db.close()

    return results


@app.post("/shipments/{mawb}/customs-status")
def update_customs_status(
    mawb: str,
    status: str,
    source: str = "manual",
):
    allowed_statuses = ["Pending", "Held", "Passed", "Released", "Unknown"]

    if status not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Status must be one of: {allowed_statuses}",
        )

    db = SessionLocal()

    shipment = (
        db.query(Shipment)
        .filter(Shipment.mawb == mawb)
        .first()
    )

    if not shipment:
        db.close()
        raise HTTPException(
            status_code=404,
            detail="Shipment not found",
        )

    shipment.customs_status = status
    shipment.customs_status_source = source
    shipment.customs_status_updated_at = datetime.utcnow()

    db.commit()
    db.refresh(shipment)
    db.close()

    return shipment

@app.post("/check-gmail-departures")
def check_gmail_departures():
    return check_gmail_for_departures()

@app.post("/check-gmail")
def check_gmail():
    return check_gmail_for_shipments()

@app.post("/check-gmail-all")
def check_gmail_all():
    return check_all_gmail_for_shipments()

@app.post("/check-gmail-customs")
def check_gmail_customs():
    return check_gmail_for_customs_status()

@app.post("/upload-shipment")
async def upload_shipment(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Please upload a ZIP file.")

    shipment_id = str(uuid4())
    shipment_folder = UPLOAD_DIR / shipment_id
    shipment_folder.mkdir(parents=True, exist_ok=True)

    zip_path = shipment_folder / file.filename

    with open(zip_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    extracted_folder = shipment_folder / "extracted"

    result = process_shipment_zip(
        zip_path=zip_path,
        extracted_folder=extracted_folder,
        shipment_id=shipment_id,
    )

    result["uploaded_file"] = file.filename

    return result