from sqlalchemy import Column, String, DateTime
from datetime import datetime

from app.database import Base


class Shipment(Base):
    __tablename__ = "shipments"

    id = Column(String, primary_key=True, index=True)

    mawb = Column(String, index=True)
    invoice_number = Column(String, index=True)
    invoice_date = Column(String)

    shipper = Column(String)
    consignee = Column(String)
    departure_airport = Column(String)

    total_value = Column(String)
    total_quantity = Column(String)
    total_cartons = Column(String)
    net_weight = Column(String)
    gross_weight = Column(String)

    customs_status = Column(String, default="Pending")
    customs_status_source = Column(String)
    customs_status_updated_at = Column(DateTime)

    delivery_status = Column(String, default="Pending")
    delivery_status_time = Column(DateTime)
    delivery_status_source = Column(String)
    delivery_status_updated_at = Column(DateTime)

    created_at = Column(DateTime, default=datetime.utcnow)


class Document(Base):
    __tablename__ = "documents"

    id = Column(String, primary_key=True)
    shipment_id = Column(String)

    filename = Column(String)
    document_type = Column(String)
    file_path = Column(String)


class EmailImport(Base):
    __tablename__ = "email_imports"

    id = Column(String, primary_key=True)

    gmail_message_id = Column(String, index=True)
    attachment_filename = Column(String)
    attachment_hash = Column(String, index=True)

    shipment_id = Column(String)

    processed_at = Column(DateTime, default=datetime.utcnow)

class DepartureEmailImport(Base):
    __tablename__ = "departure_email_imports"

    id = Column(String, primary_key=True)

    gmail_message_id = Column(String, unique=True, index=True)

    processed_at = Column(DateTime)