"""Accounts Payable (AP) Invoice lifecycle, payments, PO/Shipment generation, and summaries."""

from datetime import date, datetime, timedelta
import re
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..models import (
    InventoryItem,
    Invoice,
    InvoiceItem,
    InvoicePayment,
    PurchaseOrder,
    Shipment,
)
from .po_service import ensure_po_items, get_po_number


def _parse_terms_days(terms: str) -> int:
    m = re.search(r"(\d+)", terms or "")
    if m:
        return max(0, int(m.group(1)))
    if "due on receipt" in (terms or "").lower():
        return 0
    return 30


def _compute_due_date(issue_date_str: str, terms: str) -> str:
    try:
        base = datetime.strptime(issue_date_str, "%Y-%m-%d").date()
    except ValueError:
        base = date.today()
    return (base + timedelta(days=_parse_terms_days(terms))).isoformat()


def _is_invoice_overdue(inv: Invoice) -> bool:
    if inv.status in ("Paid", "Void", "Draft"):
        return False
    balance = round(float(inv.total_amount) - float(inv.amount_paid or 0), 2)
    if balance <= 0.01:
        return False
    try:
        due = datetime.strptime(inv.due_date, "%Y-%m-%d").date()
        return due < date.today()
    except Exception:
        return False


def _next_invoice_number(db: Session) -> str:
    rows = db.query(Invoice.invoice_number).all()
    max_num = 1000
    for (code,) in rows:
        m = re.search(r"(\d+)$", code or "")
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"INV-US-{max_num + 1}"


def serialize_invoice(db: Session, inv: Invoice) -> dict[str, Any]:
    items = (
        db.query(InvoiceItem)
        .filter(InvoiceItem.invoice_id == inv.id)
        .order_by(InvoiceItem.id.asc())
        .all()
    )
    payments = (
        db.query(InvoicePayment)
        .filter(InvoicePayment.invoice_id == inv.id)
        .order_by(InvoicePayment.id.desc())
        .all()
    )
    po_number = None
    if inv.po_id:
        po = db.query(PurchaseOrder).filter(PurchaseOrder.id == inv.po_id).first()
        if po:
            po_number = get_po_number(po)

    balance_due = max(0.0, round(float(inv.total_amount) - float(inv.amount_paid or 0), 2))
    overdue = _is_invoice_overdue(inv)

    return {
        "id": inv.id,
        "invoiceNumber": inv.invoice_number,
        "vendorInvoiceRef": inv.vendor_invoice_ref,
        "poId": inv.po_id,
        "poNumber": po_number,
        "shipmentId": inv.shipment_id,
        "vendor": inv.vendor,
        "warehouse": inv.warehouse,
        "currency": inv.currency or "USD",
        "issueDate": inv.issue_date,
        "dueDate": inv.due_date,
        "paymentTerms": inv.payment_terms or "Net 30",
        "subtotal": round(float(inv.subtotal), 2),
        "taxRate": round(float(inv.tax_rate or 0), 2),
        "taxAmount": round(float(inv.tax_amount or 0), 2),
        "freightCost": round(float(inv.freight_cost or 0), 2),
        "discount": round(float(inv.discount or 0), 2),
        "totalAmount": round(float(inv.total_amount), 2),
        "amountPaid": round(float(inv.amount_paid or 0), 2),
        "balanceDue": balance_due,
        "status": inv.status,
        "isOverdue": overdue,
        "notes": inv.notes,
        "createdBy": inv.created_by,
        "createdAt": inv.created_at.strftime("%b %d, %H:%M UTC") if inv.created_at else "",
        "items": [
            {
                "id": it.id,
                "sku": it.sku,
                "description": it.description,
                "quantity": int(it.quantity),
                "unitPrice": round(float(it.unit_price), 2),
                "lineTotal": round(float(it.line_total), 2),
            }
            for it in items
        ],
        "payments": [
            {
                "id": p.id,
                "amount": round(float(p.amount), 2),
                "method": p.method,
                "reference": p.reference,
                "paidAt": p.paid_at,
                "recordedBy": p.recorded_by,
            }
            for p in payments
        ],
    }


def _recalc_totals(inv: Invoice, subtotal: float) -> None:
    tax_rate = max(0.0, float(inv.tax_rate or 0.0))
    tax_amount = round(subtotal * (tax_rate / 100.0), 2)
    freight = max(0.0, float(inv.freight_cost or 0.0))
    discount = max(0.0, float(inv.discount or 0.0))
    total = max(0.0, round(subtotal + tax_amount + freight - discount, 2))
    inv.subtotal = round(subtotal, 2)
    inv.tax_amount = tax_amount
    inv.total_amount = total


def create_invoice(
    db: Session,
    data: dict[str, Any],
    created_by: str,
    initial_status: str = "Draft",
) -> Invoice:
    raw_items = data.get("items") or []
    if not raw_items:
        raise ValueError("Invoice must include at least one line item")

    issue_date = (data.get("issueDate") or "").strip() or date.today().isoformat()
    terms = (data.get("paymentTerms") or "Net 30").strip()
    due_date = (data.get("dueDate") or "").strip() or _compute_due_date(issue_date, terms)

    inv = Invoice(
        invoice_number=_next_invoice_number(db),
        vendor_invoice_ref=(data.get("vendorInvoiceRef") or "").strip() or None,
        po_id=data.get("poId"),
        shipment_id=(data.get("shipmentId") or "").strip() or None,
        vendor=data["vendor"].strip(),
        warehouse=(data.get("warehouse") or "Chicago Midwest Hub").strip(),
        currency="USD",
        issue_date=issue_date,
        due_date=due_date,
        payment_terms=terms,
        tax_rate=float(data.get("taxRate") or 0.0),
        freight_cost=float(data.get("freightCost") or 0.0),
        discount=float(data.get("discount") or 0.0),
        amount_paid=0.0,
        status=initial_status,
        notes=(data.get("notes") or "").strip() or None,
        created_by=created_by,
        updated_at=datetime.utcnow(),
    )
    db.add(inv)
    db.flush()

    subtotal = 0.0
    for entry in raw_items:
        qty = int(entry["quantity"])
        unit_price = float(entry["unitPrice"])
        line_total = round(qty * unit_price, 2)
        subtotal += line_total
        db.add(
            InvoiceItem(
                invoice_id=inv.id,
                sku=(entry.get("sku") or "").strip().upper() or None,
                description=entry["description"].strip(),
                quantity=qty,
                unit_price=unit_price,
                line_total=line_total,
            )
        )

    _recalc_totals(inv, subtotal)
    db.commit()
    db.refresh(inv)
    return inv


def create_invoice_from_po(
    db: Session,
    po: PurchaseOrder,
    created_by: str,
) -> Invoice:
    """Generate a Draft AP Invoice pre-filled from a Purchase Order and its line items."""
    lines = ensure_po_items(db, po)
    po_num = get_po_number(po)
    linked_shp = db.query(Shipment).filter(Shipment.order_ref == po_num).first()

    items_payload = [
        {
            "sku": ln.sku,
            "description": ln.description,
            "quantity": int(ln.ordered_qty),
            "unitPrice": float(ln.unit_price),
        }
        for ln in lines
    ]
    tax_rate = 0.0
    po_sub = sum(float(ln.line_total) for ln in lines)
    if po.tax_amount and po_sub > 0:
        tax_rate = round((float(po.tax_amount) / po_sub) * 100.0, 2)

    return create_invoice(
        db,
        {
            "vendor": po.supplier,
            "vendorInvoiceRef": f"BILL-{po_num}",
            "poId": po.id,
            "shipmentId": linked_shp.id if linked_shp else None,
            "warehouse": po.warehouse or "Chicago Midwest Hub",
            "paymentTerms": po.payment_terms or "Net 30",
            "taxRate": tax_rate,
            "freightCost": float(po.shipping_cost or 0.0),
            "discount": 0.0,
            "notes": f"Generated from {po_num}." + (f" {po.notes}" if po.notes else ""),
            "items": items_payload,
        },
        created_by=created_by,
        initial_status="Draft",
    )


def create_invoice_from_shipment(
    db: Session,
    shipment: Shipment,
    created_by: str,
) -> Invoice:
    """Generate a Draft AP Invoice pre-filled from a Shipment record."""
    qty = max(1, int(shipment.quantity or 1))
    unit_price = round(float(shipment.value_eur or 0) / qty, 2)
    vendor_name = shipment.carrier
    po_id = None
    if shipment.order_ref and shipment.order_ref.startswith("PO-US-"):
        m = re.search(r"(\d+)$", shipment.order_ref)
        if m:
            po = db.query(PurchaseOrder).filter(PurchaseOrder.id == int(m.group(1))).first()
            if po:
                po_id = po.id
                vendor_name = po.supplier

    inv_item = db.query(InventoryItem).filter(InventoryItem.sku == shipment.sku).first() if shipment.sku else None
    warehouse = inv_item.warehouse if inv_item else f"{shipment.destination} Hub"

    return create_invoice(
        db,
        {
            "vendor": vendor_name,
            "vendorInvoiceRef": f"SHP-BILL-{shipment.id}",
            "poId": po_id,
            "shipmentId": shipment.id,
            "warehouse": warehouse,
            "paymentTerms": "Net 30",
            "taxRate": 0.0,
            "freightCost": 0.0,
            "discount": 0.0,
            "notes": f"Generated from shipment {shipment.id} ({shipment.origin} → {shipment.destination}).",
            "items": [
                {
                    "sku": shipment.sku,
                    "description": shipment.cargo,
                    "quantity": qty,
                    "unitPrice": unit_price,
                }
            ],
        },
        created_by=created_by,
        initial_status="Draft",
    )


def update_invoice(db: Session, inv: Invoice, data: dict[str, Any]) -> Invoice:
    if inv.status != "Draft":
        raise ValueError("Only Draft invoices can be edited")

    if data.get("vendor") is not None:
        inv.vendor = data["vendor"].strip()
    if "vendorInvoiceRef" in data and data["vendorInvoiceRef"] is not None:
        inv.vendor_invoice_ref = data["vendorInvoiceRef"].strip() or None
    if data.get("warehouse") is not None:
        inv.warehouse = data["warehouse"].strip()
    if data.get("issueDate") is not None:
        inv.issue_date = data["issueDate"].strip()
    if data.get("paymentTerms") is not None:
        inv.payment_terms = data["paymentTerms"].strip()
    if data.get("dueDate") is not None:
        inv.due_date = data["dueDate"].strip()
    elif data.get("issueDate") is not None or data.get("paymentTerms") is not None:
        inv.due_date = _compute_due_date(inv.issue_date, inv.payment_terms)
    if data.get("taxRate") is not None:
        inv.tax_rate = float(data["taxRate"])
    if data.get("freightCost") is not None:
        inv.freight_cost = float(data["freightCost"])
    if data.get("discount") is not None:
        inv.discount = float(data["discount"])
    if "notes" in data and data["notes"] is not None:
        inv.notes = data["notes"].strip() or None

    raw_items = data.get("items")
    if raw_items is not None:
        if len(raw_items) == 0:
            raise ValueError("Invoice must keep at least one line item")
        db.query(InvoiceItem).filter(InvoiceItem.invoice_id == inv.id).delete()
        subtotal = 0.0
        for entry in raw_items:
            qty = int(entry["quantity"])
            unit_price = float(entry["unitPrice"])
            line_total = round(qty * unit_price, 2)
            subtotal += line_total
            db.add(
                InvoiceItem(
                    invoice_id=inv.id,
                    sku=(entry.get("sku") or "").strip().upper() or None,
                    description=entry["description"].strip(),
                    quantity=qty,
                    unit_price=unit_price,
                    line_total=line_total,
                )
            )
    else:
        subtotal = sum(
            float(it.line_total)
            for it in db.query(InvoiceItem).filter(InvoiceItem.invoice_id == inv.id).all()
        )

    _recalc_totals(inv, subtotal)
    inv.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(inv)
    return inv


def issue_invoice(db: Session, inv: Invoice) -> Invoice:
    if inv.status != "Draft":
        raise ValueError(f"Invoice is already '{inv.status}'")
    inv.status = "Issued"
    inv.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(inv)
    return inv


def record_invoice_payment(
    db: Session,
    inv: Invoice,
    amount: float,
    method: str,
    reference: Optional[str],
    paid_at: Optional[str],
    recorded_by: str,
) -> Invoice:
    if inv.status in ("Void", "Paid"):
        raise ValueError(f"Cannot record payment on a '{inv.status}' invoice")
    balance = round(float(inv.total_amount) - float(inv.amount_paid or 0), 2)
    pay_amt = round(float(amount), 2)
    if pay_amt <= 0:
        raise ValueError("Payment amount must be greater than zero")
    if pay_amt > balance + 0.01:
        raise ValueError(f"Payment (${pay_amt:,.2f}) exceeds remaining balance (${balance:,.2f})")

    db.add(
        InvoicePayment(
            invoice_id=inv.id,
            amount=pay_amt,
            method=(method or "ACH").strip(),
            reference=(reference or "").strip() or None,
            paid_at=(paid_at or "").strip() or date.today().isoformat(),
            recorded_by=recorded_by,
        )
    )
    inv.amount_paid = round(float(inv.amount_paid or 0) + pay_amt, 2)
    if inv.amount_paid + 0.01 >= float(inv.total_amount):
        inv.amount_paid = float(inv.total_amount)
        inv.status = "Paid"
    else:
        inv.status = "Partially Paid"
    inv.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(inv)
    return inv


def void_invoice(db: Session, inv: Invoice) -> Invoice:
    if inv.status == "Void":
        raise ValueError("Invoice is already Void")
    if inv.status == "Paid":
        raise ValueError("Cannot void a fully Paid invoice")
    inv.status = "Void"
    inv.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(inv)
    return inv


def compute_procurement_summary(db: Session) -> dict[str, Any]:
    pos = db.query(PurchaseOrder).all()
    open_pos = [p for p in pos if p.status in ("Drafted", "Ordered", "Partially Received")]
    pending_receipts = [p for p in pos if p.status in ("Ordered", "Partially Received")]

    invoices = db.query(Invoice).all()
    active_invs = [i for i in invoices if i.status != "Void"]
    unpaid_invs = [
        i for i in active_invs if i.status != "Paid" and (float(i.total_amount) - float(i.amount_paid or 0)) > 0.01
    ]
    overdue_invs = [i for i in unpaid_invs if _is_invoice_overdue(i)]

    return {
        "openPoCount": len(open_pos),
        "openPoValue": round(sum(float(p.total_eur or 0) for p in open_pos), 2),
        "pendingReceiptCount": len(pending_receipts),
        "totalInvoiceCount": len(active_invs),
        "totalInvoicedValue": round(sum(float(i.total_amount or 0) for i in active_invs), 2),
        "unpaidInvoiceCount": len(unpaid_invs),
        "outstandingBalance": round(
            sum(max(0.0, float(i.total_amount) - float(i.amount_paid or 0)) for i in unpaid_invs),
            2,
        ),
        "overdueInvoiceCount": len(overdue_invs),
        "overdueBalance": round(
            sum(max(0.0, float(i.total_amount) - float(i.amount_paid or 0)) for i in overdue_invs),
            2,
        ),
    }
