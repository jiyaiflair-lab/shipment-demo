"""Single source of truth for inventory mutations, inbound rollup, and SKU recalculation."""

import re
from typing import Any, Optional
from sqlalchemy.orm import Session

from ..models import Hub, InventoryItem, Shipment
from .forecast_service import compute_sku_forecast


def compute_inbound_summary(sku: str, shipments: Optional[list[Shipment]]) -> dict[str, Any]:
    """Summarize open inbound shipment units linked to a SKU."""
    inbound_qty = 0
    delayed_qty = 0
    on_time_ids: list[str] = []
    delayed_ids: list[str] = []

    for shp in shipments or []:
        if getattr(shp, "status", None) == "Delivered":
            continue
        if (getattr(shp, "sku", None) or "").strip() != sku:
            continue
        qty = int(getattr(shp, "quantity", None) or 0)
        if qty <= 0:
            continue
        inbound_qty += qty
        if shp.status in ("At Risk", "Delayed") or float(getattr(shp, "delay_hours", 0.0) or 0.0) >= 6.0:
            delayed_qty += qty
            delayed_ids.append(shp.id)
        else:
            on_time_ids.append(shp.id)

    return {
        "inboundQty": inbound_qty,
        "inboundDelayedQty": delayed_qty,
        "onTimeIds": on_time_ids,
        "delayedIds": delayed_ids,
    }


def find_hub_for_warehouse(warehouse: str, hubs: list[Hub]) -> Optional[Hub]:
    """Match a warehouse name (e.g. 'Chicago Midwest Hub') to its Hub ORM row."""
    wh_low = (warehouse or "").lower()
    for h in hubs:
        if h.short.lower() in wh_low or h.name.lower() in wh_low:
            return h
    return None


def recalculate_sku(
    db: Session,
    item: InventoryItem,
    shipments: Optional[list[Shipment]] = None,
    demand_multiplier: float = 1.0,
) -> InventoryItem:
    """Recompute forecast, DoS, status, and reorder qty from live stock + inbound shipments."""
    all_shipments = shipments if shipments is not None else db.query(Shipment).all()
    fc = compute_sku_forecast(item, shipments=all_shipments, demand_multiplier=demand_multiplier)
    item.daily_burn = fc["dailyBurn"]
    item.stockout_in_days = fc["stockoutInDays"]
    item.status = fc["status"]
    item.recommended_reorder = fc["recommendedReorder"]
    item.ai_confidence = fc["aiConfidence"]
    item.forecast_note = fc["forecastNote"]
    item.series = fc["series"]
    return item


def receive_stock(
    db: Session,
    item: InventoryItem,
    qty: int,
    shipments: Optional[list[Shipment]] = None,
    clear_po_drafted: bool = True,
) -> InventoryItem:
    """Atomically add incoming units to a SKU and recalculate its forecast/status."""
    add_qty = max(0, int(qty))
    if add_qty > 0:
        item.current_stock = int(item.current_stock) + add_qty
    if clear_po_drafted:
        item.po_drafted = False
    return recalculate_sku(db, item, shipments=shipments)


def transfer_stock(
    db: Session,
    from_item: InventoryItem,
    to_item: Optional[InventoryItem],
    qty: int,
    shipments: Optional[list[Shipment]] = None,
) -> tuple[InventoryItem, Optional[InventoryItem]]:
    """Atomically move surplus units between two SKUs/DCs, enforcing safety floor."""
    move_qty = int(qty)
    if move_qty <= 0:
        raise ValueError("Transfer quantity must be positive")
    available_surplus = int(from_item.current_stock) - int(from_item.safety_stock)
    if available_surplus < move_qty:
        raise ValueError(
            f"Insufficient surplus stock on {from_item.sku} at {from_item.warehouse} "
            f"(available above safety floor: {max(0, available_surplus)}, requested: {move_qty})"
        )

    all_shipments = shipments if shipments is not None else db.query(Shipment).all()
    from_item.current_stock = int(from_item.current_stock) - move_qty
    recalculate_sku(db, from_item, shipments=all_shipments)

    if to_item is not None and to_item.sku != from_item.sku:
        to_item.current_stock = int(to_item.current_stock) + move_qty
        recalculate_sku(db, to_item, shipments=all_shipments)

    return from_item, to_item


def next_sku_id(db: Session) -> str:
    """Generate the next sequential SKU-XXX id above existing records."""
    existing = [row[0] for row in db.query(InventoryItem.sku).all()]
    max_num = 915
    for code in existing:
        m = re.search(r"(\d+)$", code or "")
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"SKU-{max_num + 1}"


def create_inventory_item(db: Session, data: dict[str, Any]) -> InventoryItem:
    """Create a new InventoryItem, seed 6 weeks of baseline demand, and run live GBR forecast."""
    raw_sku = (data.get("sku") or "").strip().upper()
    sku = raw_sku if raw_sku else next_sku_id(db)
    if db.query(InventoryItem).filter(InventoryItem.sku == sku).first():
        raise ValueError(f"SKU '{sku}' already exists")

    daily_burn = max(1, int(data["dailyBurn"]))
    safety_stock = max(0, int(data["safetyStock"]))
    reorder_point = (
        int(data["reorderPoint"])
        if data.get("reorderPoint") is not None
        else int(round(safety_stock * 1.35))
    )

    weekly_base = daily_burn * 7
    weights = [0.88, 0.92, 0.95, 0.97, 0.99, 1.0]
    series = [
        {
            "week": f"W-{6 - idx}",
            "actual": max(1, int(round(weekly_base * w))),
            "forecast": max(1, int(round(weekly_base * w))) if idx == 5 else None,
            "low": max(1, int(round(weekly_base * w))) if idx == 5 else None,
            "high": max(1, int(round(weekly_base * w))) if idx == 5 else None,
        }
        for idx, w in enumerate(weights)
    ]

    current_stock = max(0, int(data["currentStock"]))
    item = InventoryItem(
        sku=sku,
        name=data["name"].strip(),
        warehouse=data["warehouse"].strip(),
        category=data["category"].strip(),
        supplier=data["supplier"].strip(),
        current_stock=current_stock,
        safety_stock=safety_stock,
        reorder_point=reorder_point,
        daily_burn=daily_burn,
        lead_time_days=max(1, int(data["leadTimeDays"])),
        unit_cost=max(1, int(data["unitCost"])),
        recommended_reorder=0,
        status="Healthy",
        stockout_in_days=round(current_stock / daily_burn, 1),
        ai_confidence=90,
        po_drafted=False,
        forecast_note="",
        series=series,
    )

    all_shipments = db.query(Shipment).all()
    recalculate_sku(db, item, shipments=all_shipments)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item
