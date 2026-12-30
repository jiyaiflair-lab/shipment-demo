from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, Float, Integer, JSON, String, Text

from .database import Base, is_sqlite

if not is_sqlite:
    try:
        from pgvector.sqlalchemy import Vector
    except ImportError:
        Vector = None
else:
    Vector = None


class Hub(Base):
    __tablename__ = "hubs"

    id = Column(String(20), primary_key=True)
    name = Column(String(120), nullable=False)
    short = Column(String(40), nullable=False)
    x = Column(Integer, nullable=False)
    y = Column(Integer, nullable=False)
    status = Column(String(30), nullable=False, default="normal")
    dwell_hrs = Column(Float, nullable=False, default=0.0)


class Shipment(Base):
    __tablename__ = "shipments"

    id = Column(String(20), primary_key=True)
    order_ref = Column(String(40), nullable=False)
    cargo = Column(String(120), nullable=False)
    category = Column(String(60), nullable=False)
    mode = Column(String(30), nullable=False)
    carrier = Column(String(80), nullable=False)
    origin_id = Column(String(20), nullable=False)
    origin = Column(String(80), nullable=False)
    dest_id = Column(String(20), nullable=False)
    destination = Column(String(80), nullable=False)
    status = Column(String(30), nullable=False)
    risk_score = Column(Integer, nullable=False)
    confidence = Column(Integer, nullable=False)
    value_eur = Column(Integer, nullable=False)
    sku = Column(String(30), nullable=True, index=True)
    quantity = Column(Integer, nullable=True)
    inventory_applied = Column(Boolean, nullable=False, default=False)
    planned_eta = Column(String(40), nullable=False)
    predicted_eta = Column(String(40), nullable=False)
    delay_hours = Column(Float, nullable=False, default=0.0)
    sla_remaining_hrs = Column(Integer, nullable=False, default=0)
    temperature = Column(String(60), nullable=False)
    weather_signal = Column(String(160), nullable=False)
    ai_summary = Column(Text, nullable=False)
    risk_drivers = Column(JSON, nullable=False, default=list)
    mitigations = Column(JSON, nullable=False, default=list)
    milestones = Column(JSON, nullable=False, default=list)


class InventoryItem(Base):
    __tablename__ = "inventory_items"

    sku = Column(String(30), primary_key=True)
    name = Column(String(120), nullable=False)
    warehouse = Column(String(80), nullable=False)
    category = Column(String(60), nullable=False)
    current_stock = Column(Integer, nullable=False)
    safety_stock = Column(Integer, nullable=False)
    reorder_point = Column(Integer, nullable=False)
    daily_burn = Column(Integer, nullable=False)
    lead_time_days = Column(Integer, nullable=False)
    unit_cost = Column(Integer, nullable=False)
    recommended_reorder = Column(Integer, nullable=False)
    supplier = Column(String(120), nullable=False)
    status = Column(String(30), nullable=False)
    stockout_in_days = Column(Float, nullable=False)
    ai_confidence = Column(Integer, nullable=False)
    po_drafted = Column(Boolean, nullable=False, default=False)
    forecast_note = Column(Text, nullable=False)
    series = Column(JSON, nullable=False, default=list)


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    po_number = Column(String(40), nullable=True, index=True)
    sku = Column(String(30), nullable=False, index=True)
    supplier = Column(String(120), nullable=False)
    warehouse = Column(String(80), nullable=True)
    quantity = Column(Integer, nullable=False)
    subtotal = Column(Integer, nullable=False, default=0)
    tax_amount = Column(Integer, nullable=False, default=0)
    shipping_cost = Column(Integer, nullable=False, default=0)
    total_eur = Column(Integer, nullable=False)
    expected_delivery = Column(String(40), nullable=True)
    payment_terms = Column(String(40), nullable=False, default="Net 30")
    notes = Column(Text, nullable=True)
    created_by = Column(String(120), nullable=True)
    status = Column(String(30), nullable=False, default="Drafted")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, default=datetime.utcnow, onupdate=datetime.utcnow)


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    po_id = Column(Integer, nullable=False, index=True)
    sku = Column(String(30), nullable=False, index=True)
    description = Column(String(180), nullable=False)
    ordered_qty = Column(Integer, nullable=False)
    received_qty = Column(Integer, nullable=False, default=0)
    unit_price = Column(Float, nullable=False)
    line_total = Column(Float, nullable=False)


class Invoice(Base):
    """Accounts Payable (AP) supplier invoice."""

    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, autoincrement=True)
    invoice_number = Column(String(40), unique=True, nullable=False, index=True)
    vendor_invoice_ref = Column(String(60), nullable=True)
    po_id = Column(Integer, nullable=True, index=True)
    shipment_id = Column(String(20), nullable=True, index=True)
    vendor = Column(String(120), nullable=False)
    warehouse = Column(String(80), nullable=False, default="Chicago Midwest Hub")
    currency = Column(String(10), nullable=False, default="USD")
    issue_date = Column(String(20), nullable=False)
    due_date = Column(String(20), nullable=False)
    payment_terms = Column(String(40), nullable=False, default="Net 30")
    subtotal = Column(Float, nullable=False, default=0.0)
    tax_rate = Column(Float, nullable=False, default=0.0)
    tax_amount = Column(Float, nullable=False, default=0.0)
    freight_cost = Column(Float, nullable=False, default=0.0)
    discount = Column(Float, nullable=False, default=0.0)
    total_amount = Column(Float, nullable=False, default=0.0)
    amount_paid = Column(Float, nullable=False, default=0.0)
    status = Column(String(30), nullable=False, default="Draft")
    notes = Column(Text, nullable=True)
    created_by = Column(String(120), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=True, default=datetime.utcnow, onupdate=datetime.utcnow)


class InvoiceItem(Base):
    __tablename__ = "invoice_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    invoice_id = Column(Integer, nullable=False, index=True)
    sku = Column(String(30), nullable=True)
    description = Column(String(180), nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Float, nullable=False)
    line_total = Column(Float, nullable=False)


class InvoicePayment(Base):
    __tablename__ = "invoice_payments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    invoice_id = Column(Integer, nullable=False, index=True)
    amount = Column(Float, nullable=False)
    method = Column(String(40), nullable=False, default="ACH")
    reference = Column(String(80), nullable=True)
    paid_at = Column(String(30), nullable=False)
    recorded_by = Column(String(120), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class ExceptionRecord(Base):
    __tablename__ = "exceptions"

    id = Column(String(20), primary_key=True)
    shipment_id = Column(String(20), nullable=False)
    title = Column(String(180), nullable=False)
    severity = Column(String(30), nullable=False)
    status = Column(String(30), nullable=False)
    sla_timer = Column(String(40), nullable=False)
    detected_at = Column(String(40), nullable=False)
    nlp_entities = Column(JSON, nullable=False, default=list)
    description = Column(Text, nullable=False)
    rag_actions = Column(JSON, nullable=False, default=list)
    chat_channel = Column(String(60), nullable=False)
    escalated = Column(Boolean, nullable=False, default=False)
    escalated_at = Column(String(40), nullable=True)
    default_chat_message = Column(Text, nullable=False)


class EscalationLog(Base):
    __tablename__ = "escalation_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    exception_id = Column(String(20), nullable=False, index=True)
    channel = Column(String(60), nullable=False)
    message = Column(Text, nullable=False)
    delivery_mode = Column(String(30), nullable=False, default="recorded")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_docs"

    id = Column(String(60), primary_key=True)
    title = Column(String(180), nullable=False)
    excerpt = Column(Text, nullable=False)
    # Uses pgvector VECTOR(1536) on PostgreSQL; JSON embedding fallback on SQLite
    embedding = Column(Vector(1536) if Vector is not None else JSON, nullable=True)


class CopilotSession(Base):
    __tablename__ = "copilot_sessions"

    session_id = Column(String(80), primary_key=True)
    pinned_shipments = Column(JSON, nullable=False, default=list)
    pinned_skus = Column(JSON, nullable=False, default=list)
    pinned_hubs = Column(JSON, nullable=False, default=list)
    pinned_topic = Column(String(120), nullable=True)
    recent_messages = Column(JSON, nullable=False, default=list)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(160), unique=True, index=True, nullable=False)
    role = Column(String(80), nullable=False, default="Lead Supply Planner")
    password_hash = Column(String(256), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
