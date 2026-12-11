"""Purchase Order lifecycle serialization and live Slack Block Kit PO notifications."""

from typing import Any, Optional

from ..config import settings
from ..models import InventoryItem, PurchaseOrder
from .http_client import get_http_client


def _clean(raw: str) -> str:
    return (raw or "").strip().strip('"').strip("'").strip()


def _po_slack_url() -> Optional[str]:
    return _clean(settings.slack_po_webhook_url) or _clean(settings.slack_webhook_url) or None


def get_po_notification_status() -> dict[str, bool]:
    return {"slackConfigured": bool(_po_slack_url())}


def format_po_number(po_id: int) -> str:
    return f"PO-EU-{po_id:04d}"


def serialize_po(po: PurchaseOrder, item: Optional[InventoryItem] = None) -> dict[str, Any]:
    return {
        "id": po.id,
        "poNumber": format_po_number(po.id),
        "sku": po.sku,
        "skuName": item.name if item else po.sku,
        "warehouse": item.warehouse if item else "EU Central Hub",
        "unitCost": item.unit_cost if item else (po.total_eur // max(1, po.quantity)),
        "supplier": po.supplier,
        "quantity": po.quantity,
        "totalEur": po.total_eur,
        "status": po.status,
        "createdAt": po.created_at.strftime("%b %d, %H:%M UTC") if po.created_at else "",
    }


def send_po_slack_notification(
    po: PurchaseOrder,
    item: Optional[InventoryItem],
    triggered_by: str,
    event_type: str = "ordered",
) -> dict[str, Any]:
    """Send a Slack Block Kit Purchase Order notification when Slack webhook is configured."""
    url = _po_slack_url()
    po_num = format_po_number(po.id)
    if not url:
        return {"sent": False, "detail": "Slack webhook not configured"}

    warehouse = item.warehouse if item else "EU Central Hub"
    sku_name = item.name if item else po.sku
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
                {"type": "mrkdwn", "text": f"*SKU:*\n`{po.sku}` — {sku_name}"},
                {"type": "mrkdwn", "text": f"*Supplier:*\n{po.supplier}"},
                {"type": "mrkdwn", "text": f"*Quantity:*\n{po.quantity:,} units"},
                {"type": "mrkdwn", "text": f"*Total Value:*\n€{po.total_eur:,}"},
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
                "text": f"{heading} — {po.quantity}x {po.sku} (€{po.total_eur:,}) · {po.supplier}",
                "blocks": blocks,
            },
            timeout=6.0,
        )
        resp.raise_for_status()
        return {"sent": True, "detail": f"Slack PO notice delivered ({po_num})"}
    except Exception as exc:
        print(f"[Slack PO Error] {po_num}: {type(exc).__name__}: {exc}")
        return {"sent": False, "detail": f"Slack webhook failed ({type(exc).__name__})"}
