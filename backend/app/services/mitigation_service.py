"""Real-time dynamic mitigation engine grounded in telemetry, DB inventory/hubs, XGBoost, and RAG SOPs."""

from datetime import datetime, timedelta
import math
from typing import Any, Optional
from sqlalchemy.orm import Session

from ..models import Hub, InventoryItem, Shipment
from .rag_service import retrieve_knowledge
from .risk_service import score_features
from .weather_service import HUB_COORDS

RISK_THRESHOLD = 50
MAX_OPTIONS = 3


def _haversine_km(origin_id: str, dest_id: str) -> float:
    c1 = HUB_COORDS.get(origin_id)
    c2 = HUB_COORDS.get(dest_id)
    if not c1 or not c2:
        return 1100.0
    lat1, lon1, _ = c1
    lat2, lon2, _ = c2
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return round(max(120.0, 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))), 0)


def _parse_eta(raw: str) -> Optional[datetime]:
    val = (raw or "").strip()
    if not val:
        return None
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(val[:16], fmt)
        except ValueError:
            continue
    try:
        parsed = datetime.strptime(val, "%b %d, %H:%M")
        return parsed.replace(year=datetime.now().year)
    except ValueError:
        return None


def _format_new_eta(base_dt: Optional[datetime], saved_hrs: float) -> str:
    anchor = base_dt or (datetime.now() + timedelta(hours=max(12.0, saved_hrs + 6.0)))
    target = anchor - timedelta(hours=saved_hrs)
    if target < datetime.now() + timedelta(hours=1):
        target = datetime.now() + timedelta(hours=2)
    return target.strftime("%b %d, %H:%M")


def _match_hub_for_warehouse(warehouse: str, hubs: list[Hub]) -> Optional[Hub]:
    wh_low = (warehouse or "").lower()
    for h in hubs:
        if h.short.lower() in wh_low or h.name.lower() in wh_low:
            return h
    return None


def _find_best_relay_hub(origin_id: str, dest_id: str, hubs: list[Hub]) -> Optional[Hub]:
    """Pick the lowest-wait hub that actually sits near the origin→destination corridor."""
    direct_km = _haversine_km(origin_id, dest_id)
    on_route = []
    for h in hubs:
        if h.id in (origin_id, dest_id):
            continue
        via_km = _haversine_km(origin_id, h.id) + _haversine_km(h.id, dest_id)
        if via_km <= direct_km * 1.35:
            on_route.append(h)
    if not on_route:
        return None
    return min(on_route, key=lambda h: float(h.dwell_hrs or 0.0))


def _find_surplus_dc(
    shipment: Shipment,
    inventory: list[InventoryItem],
    hubs: list[Hub],
) -> Optional[dict[str, Any]]:
    """Find another DC holding surplus stock in the same product category."""
    dest_low = (shipment.destination or "").lower()
    best: Optional[dict[str, Any]] = None

    for item in inventory:
        if item.category != shipment.category:
            continue
        if dest_low and dest_low in (item.warehouse or "").lower():
            continue
        surplus = int(item.current_stock) - int(item.safety_stock)
        if surplus < 80:
            continue
        transfer_qty = min(surplus, 120 if surplus >= 120 else surplus)
        src_hub = _match_hub_for_warehouse(item.warehouse, hubs)
        if best is None or surplus > best["surplus"]:
            cover_days = max(2, int(round(transfer_qty / max(1, item.daily_burn))))
            best = {
                "sku": item.sku,
                "skuName": item.name,
                "warehouse": item.warehouse,
                "hubId": src_hub.id if src_hub else None,
                "hubShort": src_hub.short if src_hub else item.warehouse,
                "qty": transfer_qty,
                "surplus": surplus,
                "coverDays": cover_days,
            }
    return best


def _find_sop_citation(db: Session, query: str) -> Optional[str]:
    try:
        docs = retrieve_knowledge(db, query, top_k=1)
        return docs[0].id if docs else None
    except Exception:
        return None


def _apply_overrides(base_features: dict[str, float], overrides: dict[str, float]) -> dict[str, float]:
    sim = dict(base_features)
    for k, v in overrides.items():
        if k in sim:
            sim[k] = float(v)
    return sim


def generate_mitigations(
    db: Session,
    shipment: Shipment,
    features: dict[str, float],
    risk_score: int,
    origin_hub: Optional[Hub] = None,
    drivers: Optional[list[dict[str, Any]]] = None,
    use_rag: bool = True,
) -> list[dict[str, Any]]:
    """Generate, price, XGBoost-score, filter, and rank real-time mitigation options."""
    if risk_score < RISK_THRESHOLD:
        return []

    hubs = db.query(Hub).all()
    inventory = db.query(InventoryItem).all()

    mode = shipment.mode or "Road"
    distance_km = max(150.0, float(features.get("distance_km") or _haversine_km(shipment.origin_id, shipment.dest_id)))
    dwell_hrs = float(features.get("hub_dwell_hrs") or (origin_hub.dwell_hrs if origin_hub else 5.0))
    weather_sev = float(features.get("weather_severity") or 1.5)
    carrier_late = float(features.get("carrier_delay_rate") or 0.05)
    customs_hold = float(features.get("customs_hold") or 0.0)
    borders = float(features.get("border_crossings") or 0.0)
    delay_hrs = float(shipment.delay_hours or 0.0)
    if delay_hrs <= 0.0 and risk_score >= 58:
        delay_hrs = round(max(3.5, (risk_score - 45) * 0.3), 1)
    value_usd = max(5000, int(shipment.value_eur or 50000))
    max_cost = max(450, int(round(value_usd * 0.12)))

    base_eta_dt = _parse_eta(shipment.predicted_eta) or _parse_eta(shipment.planned_eta)
    relay_hub = _find_best_relay_hub(shipment.origin_id, shipment.dest_id, hubs)
    surplus_dc = _find_surplus_dc(shipment, inventory, hubs)

    driver_summary = ", ".join(d.get("factor", "") for d in (drivers or [])[:2] if d.get("factor"))
    sop_citation = (
        _find_sop_citation(db, f"{shipment.cargo} {shipment.weather_signal} {driver_summary}")
        if use_rag
        else None
    )

    candidates: list[dict[str, Any]] = []

    # 1. Expedite customs / paperwork hold
    if customs_hold >= 0.5:
        saved = round(min(10.0, max(4.0, delay_hrs * 0.42)), 1)
        candidates.append(
            {
                "id": f"MIT-CUST-{shipment.id}",
                "type": "customs_clear",
                "label": f"Expedite import paperwork clearance at {shipment.origin}",
                "rationale": f"Clears active hold and cuts {shipment.origin} release wait from {dwell_hrs:.1f}h to ~{max(3.0, dwell_hrs * 0.45):.1f}h.",
                "citation": sop_citation or "Port Delay Guide §4.1",
                "costUsd": 240,
                "savedHrs": saved,
                "etaDelta": f"-{saved} hrs",
                "newPredictedEta": _format_new_eta(base_eta_dt, saved),
                "featureOverrides": {
                    "customs_hold": 0.0,
                    "hub_dwell_hrs": round(max(3.0, dwell_hrs * 0.45), 1),
                },
            }
        )

    # 2. Highway weather bypass (Road only)
    if mode == "Road" and weather_sev >= 5.0:
        detour_km = distance_km * 0.12
        cost = int(round(detour_km * 1.9 + 120))
        saved = round(max(3.5, delay_hrs * 0.65), 1)
        via_label = f" via {relay_hub.short} corridor" if relay_hub else ""
        candidates.append(
            {
                "id": f"MIT-BYP-{shipment.id}",
                "type": "highway_bypass",
                "label": f"Reroute highway around storm{via_label}",
                "rationale": f"Lowers weather exposure ({weather_sev:.1f}/10 → 2.2/10) across ~{int(distance_km + detour_km)} km detour.",
                "citation": sop_citation or "Weather Guide v3.2",
                "costUsd": cost,
                "savedHrs": saved,
                "etaDelta": f"-{saved} hrs",
                "newPredictedEta": _format_new_eta(base_eta_dt, saved),
                "featureOverrides": {
                    "weather_severity": 2.2,
                    "distance_km": round(distance_km + detour_km, 0),
                    "hub_dwell_hrs": round(max(3.0, dwell_hrs * 0.6), 1),
                },
            }
        )

    # 3. Freight rail mode switch (Road / Ocean)
    if mode in ("Road", "Ocean") and (dwell_hrs >= 9.0 or weather_sev >= 5.0 or delay_hrs >= 8.0):
        cost = int(round(distance_km * 0.48 + 260))
        saved = round(max(4.5, delay_hrs * 0.68), 1)
        candidates.append(
            {
                "id": f"MIT-RAIL-{shipment.id}",
                "type": "mode_switch_rail",
                "label": f"Switch to fast freight rail ({shipment.origin} → {shipment.destination})",
                "rationale": f"Bypasses {'port queue' if mode == 'Ocean' else 'highway delay'} and cuts hub wait to ~5.0h.",
                "citation": sop_citation or ("Port Delay Guide §4.1" if mode == "Ocean" else "Weather Guide v3.2"),
                "costUsd": cost,
                "savedHrs": saved,
                "etaDelta": f"-{saved} hrs",
                "newPredictedEta": _format_new_eta(base_eta_dt, saved),
                "featureOverrides": {
                    "mode_risk": 1.0,
                    "hub_dwell_hrs": round(min(dwell_hrs, 5.0), 1),
                    "weather_severity": round(min(weather_sev, 2.5), 1),
                    "customs_hold": 0.0,
                    "border_crossings": max(0.0, borders - 1.0),
                },
            }
        )

    # 4. Air cargo split (urgent 40% batch)
    if mode in ("Road", "Ocean") and (risk_score >= 62 or delay_hrs >= 8.0):
        cost = int(round(distance_km * 0.95 + 620))
        saved = round(max(6.0, delay_hrs * 0.88), 1)
        candidates.append(
            {
                "id": f"MIT-AIR-{shipment.id}",
                "type": "mode_switch_air",
                "label": f"Fly urgent 40% batch via Air Cargo ({shipment.origin} → {shipment.destination})",
                "rationale": f"Eliminates surface weather & hub bottlenecks for top-priority orders ({int(distance_km)} km flight).",
                "citation": sop_citation or "SLA Guide §5.3",
                "costUsd": cost,
                "savedHrs": saved,
                "etaDelta": f"-{saved} hrs",
                "newPredictedEta": _format_new_eta(base_eta_dt, saved),
                "featureOverrides": {
                    "mode_risk": 0.0,
                    "hub_dwell_hrs": round(min(dwell_hrs, 3.0), 1),
                    "weather_severity": round(min(weather_sev, 2.0), 1),
                    "customs_hold": 0.0,
                    "border_crossings": 0.0,
                },
            }
        )

    # 5. Driver swap / early relay (Road)
    if mode == "Road" and (carrier_late >= 0.12 or dwell_hrs >= 7.5 or delay_hrs >= 4.0):
        relay_name = relay_hub.short if relay_hub else "midpoint"
        saved = round(max(3.0, delay_hrs * 0.48), 1)
        candidates.append(
            {
                "id": f"MIT-RELAY-{shipment.id}",
                "type": "driver_relay",
                "label": f"Early driver swap at {relay_name} relay hub",
                "rationale": f"Avoids mandatory rest overlap using lower-wait {relay_name} hub and cuts carrier delay risk.",
                "citation": sop_citation or "Highway Guide I-95",
                "costUsd": 185,
                "savedHrs": saved,
                "etaDelta": f"-{saved} hrs",
                "newPredictedEta": _format_new_eta(base_eta_dt, saved),
                "featureOverrides": {
                    "hub_dwell_hrs": round(max(2.5, dwell_hrs * 0.45), 1),
                    "carrier_delay_rate": 0.05,
                    "weather_severity": round(max(1.5, weather_sev * 0.65), 1),
                },
            }
        )

    # 6. Air priority slot (Air mode)
    if mode == "Air" and (dwell_hrs >= 5.5 or weather_sev >= 4.5 or delay_hrs >= 3.0):
        saved = round(max(3.5, delay_hrs * 0.72), 1)
        candidates.append(
            {
                "id": f"MIT-SLOT-{shipment.id}",
                "type": "priority_flight",
                "label": f"Rebook priority night cargo flight ({shipment.origin} → {shipment.destination})",
                "rationale": "Cuts ramp wait to ~2.5h and avoids daytime weather congestion.",
                "citation": sop_citation or "SLA Guide §5.3",
                "costUsd": 540,
                "savedHrs": saved,
                "etaDelta": f"-{saved} hrs",
                "newPredictedEta": _format_new_eta(base_eta_dt, saved),
                "featureOverrides": {
                    "hub_dwell_hrs": 2.5,
                    "weather_severity": round(min(weather_sev, 1.8), 1),
                    "customs_hold": 0.0,
                },
            }
        )

    # 7. Real cross-DC surplus stock transfer
    if surplus_dc:
        transfer_km = (
            _haversine_km(surplus_dc["hubId"], shipment.dest_id)
            if surplus_dc["hubId"]
            else 900.0
        )
        cost = int(round(transfer_km * 0.42 + 160))
        candidates.append(
            {
                "id": f"MIT-STK-{shipment.id}",
                "type": "stock_transfer",
                "label": f"Pull {surplus_dc['qty']} surplus units from {surplus_dc['hubShort']} ({surplus_dc['sku']})",
                "rationale": f"{surplus_dc['warehouse']} has {surplus_dc['surplus']} units above safety floor — protects {shipment.destination} orders.",
                "citation": "Restock Guide §7.4",
                "costUsd": cost,
                "savedHrs": round(max(2.0, delay_hrs * 0.5), 1),
                "etaDelta": "Orders protected",
                "newPredictedEta": f"Buffer +{surplus_dc['coverDays']} days",
                "featureOverrides": {
                    "hub_dwell_hrs": 2.5,
                    "customs_hold": 0.0,
                    "weather_severity": 2.0,
                },
                "transferMeta": {
                    "fromSku": surplus_dc["sku"],
                    "toSku": (getattr(shipment, "sku", None) or "").strip() or None,
                    "quantity": int(surplus_dc["qty"]),
                },
            }
        )

    # Score every candidate through XGBoost and apply hard filters
    scored_options: list[dict[str, Any]] = []
    for cand in candidates:
        if cand["costUsd"] > max_cost:
            continue
        if cand["type"] != "stock_transfer" and cand["savedHrs"] < 1.5:
            continue

        sim_feats = _apply_overrides(features, cand["featureOverrides"])
        sim_res = score_features(sim_feats)
        new_risk = int(sim_res["riskScore"])
        risk_drop = risk_score - new_risk

        min_drop = 5 if cand["type"] in ("customs_clear", "stock_transfer") else 8
        if risk_drop < min_drop:
            continue

        scored_options.append(
            {
                **cand,
                "newRiskScore": new_risk,
                "riskDrop": risk_drop,
                "costDelta": f"+${cand['costUsd']:,}",
            }
        )

    if not scored_options:
        return []

    max_drop = max(o["riskDrop"] for o in scored_options) or 1
    max_saved = max(o["savedHrs"] for o in scored_options) or 1.0
    max_cand_cost = max(o["costUsd"] for o in scored_options) or 1.0

    for opt in scored_options:
        # Balanced planner utility: risk reduction + time saved vs relative cost
        cost_ratio = opt["costUsd"] / max_cand_cost
        # Slight penalty on emergency air split when a cheaper option already drops risk < 45
        emergency_penalty = 0.08 if opt["type"] == "mode_switch_air" else 0.0
        utility = (
            0.48 * (opt["riskDrop"] / max_drop)
            + 0.34 * (opt["savedHrs"] / max_saved)
            - 0.28 * cost_ratio
            - emergency_penalty
        )
        opt["utilityScore"] = round(utility, 3)

    scored_options.sort(key=lambda o: o["utilityScore"], reverse=True)

    # Keep top distinct types and mark #1 as recommended
    final: list[dict[str, Any]] = []
    seen_types: set[str] = set()
    for opt in scored_options:
        if opt["type"] in seen_types:
            continue
        seen_types.add(opt["type"])
        final.append(
            {
                "id": opt["id"],
                "type": opt["type"],
                "label": opt["label"],
                "rationale": opt["rationale"],
                "citation": opt["citation"],
                "etaDelta": opt["etaDelta"],
                "newPredictedEta": opt["newPredictedEta"],
                "newRiskScore": opt["newRiskScore"],
                "costDelta": opt["costDelta"],
                "costUsd": opt["costUsd"],
                "utilityScore": opt["utilityScore"],
                "featureOverrides": opt["featureOverrides"],
                **({"transferMeta": opt["transferMeta"]} if opt.get("transferMeta") else {}),
                "recommended": len(final) == 0,
            }
        )
        if len(final) >= MAX_OPTIONS:
            break

    return final
