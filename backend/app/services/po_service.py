"""Purchase Order lifecycle, multi-line items, partial receiving, and Slack notifications."""

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..config import settings
from ..models import (
    InventoryItem,
    Invoice,
    PurchaseOrder,
    PurchaseOrderItem,
    Shipment,
)
from .http_client import get_http_client


def _clean(raw: str) -> str:
    return (raw or "").strip().strip('"').strip("'").strip()


def _po_slack_url() -> Optional[str]:
    return _clean(settings.slack_po_webhook_url) or _clean(settings.slack_webhook_url) or None


def get_po_notification_status() -> dict[str, bool]:
    return {"slackConfigured": bool(_po_slack_url())}


def format_po_number(po_id: int) -> str:
    return f"PO-US-{po_id:04d}"


def get_po_number(po: PurchaseOrder) -> str:
    return po.po_number or format_po_number(po.id)


def ensure_po_items(
    db: Session,
    po: PurchaseOrder,
    items_by_sku: Optional[dict[str, InventoryItem]] = None,
) -> list[PurchaseOrderItem]:
    """Ensure every PO has at least one PurchaseOrderItem (backfills legacy single-SKU POs)."""
    existing = (
        db.query(PurchaseOrderItem)
        .filter(PurchaseOrderItem.po_id == po.id)
        .order_by(PurchaseOrderItem.id.asc())
        .all()
    )
    if existing:
        return existing

    inv = (
        items_by_sku.get(po.sku)
        if items_by_sku is not None
        else db.query(InventoryItem).filter(InventoryItem.sku == po.sku).first()
    )
    unit_price = float(inv.unit_cost) if inv else round(float(po.total_eur) / max(1, int(po.quantity)), 2)
    qty = max(1, int(po.quantity))
    received = qty if po.status == "Received" else 0
    line = PurchaseOrderItem(
        po_id=po.id,
        sku=po.sku,
        description=inv.name if inv else po.sku,
        ordered_qty=qty,
        received_qty=received,
        unit_price=unit_price,
        line_total=round(unit_price * qty, 2),
    )
    db.add(line)
    if not po.po_number:
        po.po_number = format_po_number(po.id)
    if not po.warehouse:
        po.warehouse = inv.warehouse if inv else "Chicago Midwest Hub"
    if not po.subtotal:
        po.subtotal = int(round(line.line_total))
    db.commit()
    db.refresh(line)
    return [line]


def serialize_po_item(line: PurchaseOrderItem) -> dict[str, Any]:
    return {
        "id": line.id,
        "sku": line.sku,
        "description": line.description,
        "orderedQty": int(line.ordered_qty),
        "receivedQty": int(line.received_qty or 0),
        "unitPrice": round(float(line.unit_price), 2),
        "lineTotal": round(float(line.line_total), 2),
    }


def serialize_po(
    po: PurchaseOrder,
    item: Optional[InventoryItem] = None,
    lines: Optional[list[PurchaseOrderItem]] = None,
    linked_shipment_ids: Optional[list[str]] = None,
    linked_invoice_count: int = 0,
) -> dict[str, Any]:
    po_num = get_po_number(po)
    line_objs = lines or []
    serialized_lines = [serialize_po_item(ln) for ln in line_objs]

    if not serialized_lines:
        unit_cost = item.unit_cost if item else (po.total_eur // max(1, po.quantity))
        serialized_lines = [
            {
                "id": 0,
                "sku": po.sku,
                "description": item.name if item else po.sku,
                "orderedQty": po.quantity,
                "receivedQty": po.quantity if po.status == "Received" else 0,
                "unitPrice": float(unit_cost),
                "lineTotal": float(po.total_eur),
            }
        ]

    total_ordered = sum(int(l["orderedQty"]) for l in serialized_lines)
    total_received = sum(int(l["receivedQty"]) for l in serialized_lines)
    subtotal = float(po.subtotal) if po.subtotal else sum(float(l["lineTotal"]) for l in serialized_lines)
    tax = float(po.tax_amount or 0)
    shipping = float(po.shipping_cost or 0)
    display_name = (
        f"{len(serialized_lines)} SKUs"
        if len(serialized_lines) > 1
        else (serialized_lines[0]["description"] or po.sku)
    )

    return {
        "id": po.id,
        "poNumber": po_num,
        "sku": po.sku,
        "skuName": display_name,
        "warehouse": po.warehouse or (item.warehouse if item else "Chicago Midwest Hub"),
        "unitCost": int(round(serialized_lines[0]["unitPrice"])) if serialized_lines else 0,
        "supplier": po.supplier,
        "quantity": total_ordered,
        "receivedQty": total_received,
        "subtotal": round(subtotal, 2),
        "taxAmount": round(tax, 2),
        "shippingCost": round(shipping, 2),
        "totalEur": int(round(po.total_eur)),
        "expectedDelivery": po.expected_delivery,
        "paymentTerms": po.payment_terms or "Net 30",
        "notes": po.notes,
        "createdBy": po.created_by,
        "status": po.status,
        "createdAt": po.created_at.strftime("%b %d, %H:%M UTC") if po.created_at else "",
        "items": serialized_lines,
        "linkedShipmentIds": linked_shipment_ids or [],
        "linkedInvoiceCount": linked_invoice_count,
    }


def serialize_po_rich(db: Session, po: PurchaseOrder, items_by_sku: dict[str, InventoryItem]) -> dict[str, Any]:
    lines = ensure_po_items(db, po, items_by_sku)
    po_num = get_po_number(po)
    linked_shps = [
        s.id for s in db.query(Shipment.id).filter(Shipment.order_ref == po_num).all()
    ]
    inv_count = db.query(Invoice).filter(Invoice.po_id == po.id).count()
    return serialize_po(
        po,
        item=items_by_sku.get(po.sku),
        lines=lines,
        linked_shipment_ids=linked_shps,
        linked_invoice_count=inv_count,
    )


def create_purchase_order(
    db: Session,
    data: dict[str, Any],
    created_by: str,
) -> PurchaseOrder:
    """Create a manual single- or multi-line Purchase Order."""
    raw_items = data.get("items") or []
    if not raw_items:
        raise ValueError("Purchase Order must include at least one line item")

    items_by_sku = {i.sku: i for i in db.query(InventoryItem).all()}
    prepared_lines: list[dict[str, Any]] = []
    subtotal = 0.0
    total_qty = 0

    for entry in raw_items:
        sku = (entry.get("sku") or "").strip().upper()
        if not sku:
            raise ValueError("Each line item requires a SKU")
        inv = items_by_sku.get(sku)
        qty = int(entry["orderedQty"])
        price = float(entry["unitPrice"])
        line_total = round(qty * price, 2)
        subtotal += line_total
        total_qty += qty
        prepared_lines.append(
            {
                "sku": sku,
                "description": (entry.get("description") or "").strip() or (inv.name if inv else sku),
                "ordered_qty": qty,
                "unit_price": price,
                "line_total": line_total,
            }
        )

    tax = float(data.get("taxAmount") or 0.0)
    shipping = float(data.get("shippingCost") or 0.0)
    grand_total = round(subtotal + tax + shipping)

    po = PurchaseOrder(
        sku=prepared_lines[0]["sku"],
        supplier=data["supplier"].strip(),
        warehouse=data["warehouse"].strip(),
        quantity=total_qty,
        subtotal=int(round(subtotal)),
        tax_amount=int(round(tax)),
        shipping_cost=int(round(shipping)),
        total_eur=int(grand_total),
        expected_delivery=(data.get("expectedDelivery") or "").strip() or None,
        payment_terms=(data.get("paymentTerms") or "Net 30").strip(),
        notes=(data.get("notes") or "").strip() or None,
        created_by=created_by,
        status="Drafted",
        updated_at=datetime.utcnow(),
    )
    db.add(po)
    db.flush()
    po.po_number = format_po_number(po.id)

    for ln in prepared_lines:
        db.add(
            PurchaseOrderItem(
                po_id=po.id,
                sku=ln["sku"],
                description=ln["description"],
                ordered_qty=ln["ordered_qty"],
                received_qty=0,
                unit_price=ln["unit_price"],
                line_total=ln["line_total"],
            )
        )

    db.commit()
    db.refresh(po)
    return po


def update_purchase_order(
    db: Session,
    po: PurchaseOrder,
    data: dict[str, Any],
) -> PurchaseOrder:
    """Edit a Drafted Purchase Order including its line items and charges."""
    if po.status != "Drafted":
        raise ValueError("Only Drafted Purchase Orders can be edited")

    if data.get("supplier") is not None:
        po.supplier = data["supplier"].strip()
    if data.get("warehouse") is not None:
        po.warehouse = data["warehouse"].strip()
    if "expectedDelivery" in data and data["expectedDelivery"] is not None:
        po.expected_delivery = data["expectedDelivery"].strip() or None
    if data.get("paymentTerms") is not None:
        po.payment_terms = data["paymentTerms"].strip()
    if "notes" in data and data["notes"] is not None:
        po.notes = data["notes"].strip() or None

    raw_items = data.get("items")
    if raw_items is not None:
        if len(raw_items) == 0:
            raise ValueError("Purchase Order must keep at least one line item")
        items_by_sku = {i.sku: i for i in db.query(InventoryItem).all()}
        db.query(PurchaseOrderItem).filter(PurchaseOrderItem.po_id == po.id).delete()

        subtotal = 0.0
        total_qty = 0
        first_sku = po.sku
        for idx, entry in enumerate(raw_items):
            sku = (entry.get("sku") or "").strip().upper()
            inv = items_by_sku.get(sku)
            qty = int(entry["orderedQty"])
            price = float(entry["unitPrice"])
            line_total = round(qty * price, 2)
            subtotal += line_total
            total_qty += qty
            if idx == 0:
                first_sku = sku
            db.add(
                PurchaseOrderItem(
                    po_id=po.id,
                    sku=sku,
                    description=(entry.get("description") or "").strip() or (inv.name if inv else sku),
                    ordered_qty=qty,
                    received_qty=0,
                    unit_price=price,
                    line_total=line_total,
                )
            )
        po.sku = first_sku
        po.quantity = total_qty
        po.subtotal = int(round(subtotal))
    else:
        existing_lines = ensure_po_items(db, po)
        po.subtotal = int(round(sum(float(l.line_total) for l in existing_lines)))

    if data.get("taxAmount") is not None:
        po.tax_amount = int(round(float(data["taxAmount"])))
    if data.get("shippingCost") is not None:
        po.shipping_cost = int(round(float(data["shippingCost"])))

    po.total_eur = int(round(float(po.subtotal) + float(po.tax_amount or 0) + float(po.shipping_cost or 0)))
    po.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(po)
    return po


def cancel_purchase_order(db: Session, po: PurchaseOrder) -> PurchaseOrder:
    if po.status in ("Received", "Cancelled"):
        raise ValueError(f"Cannot cancel a Purchase Order with status '{po.status}'")
    if po.status == "Partially Received":
        raise ValueError("Cannot cancel a partially received Purchase Order")
    po.status = "Cancelled"
    po.updated_at = datetime.utcnow()
    inv = db.query(InventoryItem).filter(InventoryItem.sku == po.sku).first()
    if inv and inv.po_drafted:
        inv.po_drafted = False
    db.commit()
    db.refresh(po)
    return po


def send_po_slack_notification(
    po: PurchaseOrder,
    item: Optional[InventoryItem],
    triggered_by: str,
    event_type: str = "ordered",
    line_count: int = 1,
) -> dict[str, Any]:
    """Send a Slack Block Kit Purchase Order notification when Slack webhook is configured."""
    url = _po_slack_url()
    po_num = get_po_number(po)
    if not url:
        return {"sent": False, "detail": "Slack webhook not configured"}

    warehouse = po.warehouse or (item.warehouse if item else "US Central Hub")
    sku_label = f"{line_count} SKUs" if line_count > 1 else f"`{po.sku}` — {item.name if item else po.sku}"
    is_received = event_type == "received"
    icon = "📦" if is_received else "🧾"
    heading = (
        f"{icon} Purchase Order Received · {po_num}"
        if is_received
        else f"{icon} Purchase Order Sent to Supplier · {po_num}"
    )

    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": heading[:150], "emoji": True},
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Items:*\n{sku_label}"},
                {"type": "mrkdwn", "text": f"*Supplier:*\n{po.supplier}"},
                {"type": "mrkdwn", "text": f"*Quantity:*\n{po.quantity:,} units"},
                {"type": "mrkdwn", "text": f"*Total Value:*\n${po.total_eur:,}"},
                {"type": "mrkdwn", "text": f"*Destination DC:*\n{warehouse}"},
                {"type": "mrkdwn", "text": f"*Status:*\n`{po.status}`"},
            ],
        },
        {
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": f"Meridian Tower Procurement · Actioned by {triggered_by}",
                }
            ],
        },
    ]

    try:
        resp = get_http_client().post(
            url,
            json={
                "text": f"{heading} — {po.quantity} units (${po.total_eur:,}) · {po.supplier}",
                "blocks": blocks,
            },
            timeout=6.0,
        )
        resp.raise_for_status()
        return {"sent": True, "detail": f"Slack PO notice delivered ({po_num})"}
    except Exception as exc:
        print(f"[Slack PO Error] {po_num}: {type(exc).__name__}: {exc}")
        return {"sent": False, "detail": f"Slack webhook failed ({type(exc).__name__})"}
