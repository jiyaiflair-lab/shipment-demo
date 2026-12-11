"""Dynamic shipment creation, CSV bulk ingestion, corridor geo calculation, and live ML scoring."""

import csv
import io
import math
import re
from datetime import datetime, timedelta
from typing import Any, Optional
from sqlalchemy.orm import Session

from ..models import Hub, Shipment
from .risk_service import extract_features, score_features
from .route_service import get_road_route
from .weather_service import HUB_COORDS, fetch_hub_weather, openweather_configured


def _haversine_km(origin_id: str, dest_id: str) -> float:
    """Compute approximate great-circle distance in km between two European hubs."""
    c1 = HUB_COORDS.get(origin_id)
    c2 = HUB_COORDS.get(dest_id)
    if not c1 or not c2:
        return 750.0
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


def _estimate_border_crossings(origin_id: str, dest_id: str, mode: str) -> float:
    if mode == "Air":
        return 0.0
    c_orig = origin_id.split("-")[0] if "-" in origin_id else ""
    c_dest = dest_id.split("-")[0] if "-" in dest_id else ""
    if c_orig == c_dest:
        return 0.0
    # Cross-continental corridors typically transit at least one intermediate EU border
    far_pairs = {("ES", "PL"), ("PL", "ES"), ("IT", "PL"), ("PL", "IT"), ("DE", "IT"), ("ES", "DE")}
    if (c_orig, c_dest) in far_pairs:
        return 2.0
    return 1.0


def _parse_eta_datetime(raw_eta: str) -> Optional[datetime]:
    val = (raw_eta or "").strip()
    if not val:
        return None
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(val[:16], fmt)
        except ValueError:
            continue
    # Try UI format e.g. "Dec 11, 14:00"
    try:
        parsed = datetime.strptime(val, "%b %d, %H:%M")
        return parsed.replace(year=datetime.now().year)
    except ValueError:
        return None


def _format_eta(dt: Optional[datetime], fallback: str) -> str:
    if dt is None:
        return (fallback or "").strip() or (datetime.now() + timedelta(days=2)).strftime("%b %d, %H:%M")
    return dt.strftime("%b %d, %H:%M")


def next_shipment_id(db: Session) -> str:
    """Generate sequential SHP-XXXX id above existing records."""
    existing_ids = [row[0] for row in db.query(Shipment.id).all()]
    max_num = 4135
    for sid in existing_ids:
        m = re.search(r"(\d+)$", sid or "")
        if m:
            max_num = max(max_num, int(m.group(1)))
    return f"SHP-{max_num + 1}"


def next_order_ref(db: Session) -> str:
    count = db.query(Shipment).count()
    return f"PO-EU-{8500 + count + 1}"


def _build_mitigations(
    mode: str,
    origin_short: str,
    dest_short: str,
    planned_dt: Optional[datetime],
    predicted_dt: Optional[datetime],
    delay_hours: float,
    risk_score: int,
) -> list[dict[str, Any]]:
    if risk_score < 58:
        return []

    base_dt = predicted_dt or planned_dt or (datetime.now() + timedelta(days=2))
    save_1 = round(max(3.5, delay_hours * 0.65), 1)
    save_2 = round(max(5.0, delay_hours * 0.9), 1)
    eta_1 = (base_dt - timedelta(hours=save_1)).strftime("%b %d, %H:%M")
    eta_2 = (base_dt - timedelta(hours=save_2)).strftime("%b %d, %H:%M")

    if mode == "Ocean":
        opt1_label = f"Fast-Track Rail Shuttle Diversion ({origin_short} → {dest_short})"
        opt2_label = f"Priority Air-Bridge Split Batch ({origin_short} → {dest_short})"
    elif mode == "Air":
        opt1_label = f"Priority Night Freighter Slot ({origin_short} → {dest_short})"
        opt2_label = f"Dedicated Express Road Team Relay ({origin_short} → {dest_short})"
    else:
        opt1_label = f"EU Rail-Piggyback Corridor Swap ({origin_short} → {dest_short})"
        opt2_label = f"Express Dual-Driver / Air-Split Dispatch ({origin_short} → {dest_short})"

    return [
        {
            "id": "MIT-1",
            "label": opt1_label,
            "etaDelta": f"-{save_1} hrs",
            "newPredictedEta": eta_1,
            "newRiskScore": max(18, risk_score - 44),
            "costDelta": "+€640",
            "recommended": True,
        },
        {
            "id": "MIT-2",
            "label": opt2_label,
            "etaDelta": f"-{save_2} hrs",
            "newPredictedEta": eta_2,
            "newRiskScore": max(12, risk_score - 58),
            "costDelta": "+€1,850",
            "recommended": False,
        },
    ]


def create_scored_shipment(db: Session, data: dict[str, Any]) -> Shipment:
    """Create a Shipment record, enrich with OpenWeather + XGBoost risk score, and persist."""
    origin_hub = db.query(Hub).filter(Hub.id == data["originId"]).first()
    dest_hub = db.query(Hub).filter(Hub.id == data["destId"]).first()
    if not origin_hub:
        raise ValueError(f"Unknown European origin hub '{data['originId']}'")
    if not dest_hub:
        raise ValueError(f"Unknown European destination hub '{data['destId']}'")
    if origin_hub.id == dest_hub.id:
        raise ValueError("Origin and destination hubs must be different")

    mode = data["mode"]
    category = data["category"]
    temperature = data.get("temperature") or "Ambient (15–25°C)"
    is_cold = category == "Cold-Chain" or "2–8" in temperature or "cold" in temperature.lower() or "-" in temperature

    weather_signal = "Clear EU corridor telemetry"
    weather_override: Optional[float] = None
    if openweather_configured():
        try:
            live = fetch_hub_weather(dest_hub.id) or fetch_hub_weather(origin_hub.id)
            if live:
                weather_signal = live["signalText"]
                weather_override = float(live["severity"])
        except Exception:
            weather_signal = "OpenWeather fallback · Standard EU corridor"

    distance_km = _haversine_km(origin_hub.id, dest_hub.id)
    if mode == "Road":
        osrm = get_road_route(origin_hub.id, dest_hub.id)
        if osrm and osrm.get("distanceKm"):
            distance_km = float(osrm["distanceKm"])
    border_crossings = _estimate_border_crossings(origin_hub.id, dest_hub.id, mode)

    # Create transient object for feature extraction
    shipment_id = next_shipment_id(db)
    order_ref = (data.get("orderRef") or "").strip() or next_order_ref(db)
    planned_dt = _parse_eta_datetime(data.get("plannedEta", ""))
    planned_eta_str = _format_eta(planned_dt, data.get("plannedEta", ""))

    draft = Shipment(
        id=shipment_id,
        order_ref=order_ref,
        cargo=data["cargo"].strip(),
        category=category,
        mode=mode,
        carrier=data["carrier"].strip(),
        origin_id=origin_hub.id,
        origin=origin_hub.short,
        dest_id=dest_hub.id,
        destination=dest_hub.short,
        status="In Transit",
        risk_score=15,
        confidence=85,
        value_eur=int(data["valueEur"]),
        planned_eta=planned_eta_str,
        predicted_eta=planned_eta_str,
        delay_hours=0.0,
        sla_remaining_hrs=int(data.get("slaRemainingHrs") or 36),
        temperature=temperature,
        weather_signal=weather_signal,
        ai_summary="",
        risk_drivers=[],
        mitigations=[],
        milestones=[],
    )

    feats = extract_features(draft, origin_hub=origin_hub, weather_override=weather_override)
    feats["distance_km"] = distance_km
    feats["border_crossings"] = border_crossings
    if is_cold:
        feats["cold_chain_flag"] = 1.0

    scored = score_features(feats)
    risk_score = scored["riskScore"]
    confidence = scored["confidence"]

    if risk_score >= 60:
        delay_hours = round(max(2.5, (risk_score - 45) * 0.3), 1)
        status = "At Risk"
    else:
        delay_hours = 0.0
        status = "In Transit"

    predicted_dt = (
        (planned_dt + timedelta(hours=delay_hours))
        if planned_dt is not None
        else None
    )
    predicted_eta_str = _format_eta(predicted_dt, planned_eta_str)

    top_driver = (
        scored["riskDrivers"][0]["factor"]
        if scored["riskDrivers"]
        else "Standard transit profile"
    )
    if status == "At Risk":
        ai_summary = (
            f"XGBoost flagged {origin_hub.short} → {dest_hub.short} ({int(distance_km)} km {mode}) "
            f"at {risk_score}/100 risk driven by {top_driver}. Estimated +{delay_hours}h delay."
        )
    else:
        ai_summary = (
            f"Corridor {origin_hub.short} → {dest_hub.short} ({int(distance_km)} km {mode}) "
            f"scored {risk_score}/100 risk with nominal schedule reliability."
        )

    now_str = datetime.now().strftime("%b %d, %H:%M")
    draft.status = status
    draft.risk_score = risk_score
    draft.confidence = confidence
    draft.predicted_eta = predicted_eta_str
    draft.delay_hours = delay_hours
    draft.ai_summary = ai_summary
    draft.risk_drivers = scored["riskDrivers"]
    draft.mitigations = _build_mitigations(
        mode=mode,
        origin_short=origin_hub.short,
        dest_short=dest_hub.short,
        planned_dt=planned_dt,
        predicted_dt=predicted_dt,
        delay_hours=delay_hours,
        risk_score=risk_score,
    )
    draft.milestones = [
        {"label": f"Dispatched from {origin_hub.name}", "time": now_str, "state": "done"},
        {"label": f"EU {mode} Corridor Transit ({int(distance_km)} km)", "time": "Live Telemetry", "state": "active"},
        {"label": f"Arrival Check at {dest_hub.short}", "time": f"Est. {predicted_eta_str}", "state": "upcoming"},
        {"label": "Final Receiving Dock Confirmation", "time": f"Target {planned_eta_str}", "state": "upcoming"},
    ]

    db.add(draft)
    db.commit()
    db.refresh(draft)
    return draft


def import_shipments_from_csv(db: Session, csv_text: str) -> dict[str, Any]:
    """Parse CSV text, validate European shipment rows, score and persist each valid row."""
    cleaned = (csv_text or "").strip()
    if not cleaned:
        raise ValueError("CSV content is empty")

    reader = csv.DictReader(io.StringIO(cleaned))
    if not reader.fieldnames:
        raise ValueError("CSV header row is missing")

    created: list[Shipment] = []
    errors: list[str] = []

    for idx, raw_row in enumerate(reader, start=2):
        # Normalize keys to strip whitespace and handle minor case differences
        row = {
            (k or "").strip().lower(): (v or "").strip()
            for k, v in raw_row.items()
            if k is not None
        }
        if not any(row.values()):
            continue

        try:
            mode_raw = (row.get("mode") or "Road").title()
            if mode_raw not in ("Road", "Ocean", "Air"):
                raise ValueError(f"Invalid mode '{row.get('mode')}' (use Road, Ocean, or Air)")

            payload = {
                "cargo": row.get("cargo") or "",
                "category": row.get("category") or "Industrial",
                "mode": mode_raw,
                "carrier": row.get("carrier") or "DHL Freight EU",
                "originId": (row.get("originid") or row.get("origin_id") or "").upper(),
                "destId": (row.get("destid") or row.get("dest_id") or "").upper(),
                "plannedEta": row.get("plannedeta") or row.get("planned_eta") or "",
                "valueEur": int(float(row.get("valueeur") or row.get("value_eur") or 50000)),
                "temperature": row.get("temperature") or "Ambient (15–25°C)",
                "slaRemainingHrs": int(float(row.get("slaremaininghrs") or row.get("sla_remaining_hrs") or 36)),
                "orderRef": row.get("orderref") or row.get("order_ref") or "",
            }
            if len(payload["cargo"]) < 2:
                raise ValueError("Missing cargo description")

            shp = create_scored_shipment(db, payload)
            created.append(shp)
        except Exception as exc:
            errors.append(f"Row {idx}: {exc}")

    return {"created": created, "errors": errors}


def deliver_shipment(db: Session, shipment: Shipment, commit: bool = True) -> Shipment:
    """Mark all transit milestones complete and transition shipment to Delivered."""
    now_str = datetime.now().strftime("Today, %H:%M CET")
    short_now = datetime.now().strftime("%b %d, %H:%M")

    updated_milestones: list[dict[str, Any]] = []
    for idx, m in enumerate(shipment.milestones or []):
        step = dict(m)
        step["state"] = "done"
        if idx == len(shipment.milestones or []) - 1 or str(step.get("time", "")).startswith(("Est.", "AI Est.", "Target", "Live")):
            step["time"] = short_now
        updated_milestones.append(step)

    if not updated_milestones:
        updated_milestones = [
            {"label": f"Dispatched from {shipment.origin}", "time": short_now, "state": "done"},
            {"label": f"e-CMR Signed at {shipment.destination}", "time": short_now, "state": "done"},
        ]

    shipment.milestones = updated_milestones
    shipment.status = "Delivered"
    shipment.delay_hours = 0.0
    shipment.sla_remaining_hrs = 0
    shipment.risk_score = min(int(shipment.risk_score or 8), 8)
    shipment.confidence = 99
    shipment.predicted_eta = short_now
    shipment.mitigations = []
    shipment.ai_summary = (
        f"Delivered to {shipment.destination} ({now_str}). All EU corridor checkpoints and e-CMR verified."
    )
    if commit:
        db.commit()
        db.refresh(shipment)
    return shipment


def advance_shipment_progress(db: Session, shipment: Shipment, commit: bool = True) -> Shipment:
    """Advance shipment to the next milestone checkpoint; completes delivery on final leg."""
    if shipment.status == "Delivered":
        return shipment

    short_now = datetime.now().strftime("%b %d, %H:%M")
    milestones = [dict(m) for m in (shipment.milestones or [])]

    active_idx = next((i for i, m in enumerate(milestones) if m.get("state") == "active"), None)
    if active_idx is None:
        upcoming_idx = next((i for i, m in enumerate(milestones) if m.get("state") == "upcoming"), None)
        if upcoming_idx is None:
            return deliver_shipment(db, shipment, commit=commit)
        milestones[upcoming_idx]["state"] = "active"
        milestones[upcoming_idx]["time"] = f"Live · {short_now}"
        shipment.milestones = milestones
    else:
        milestones[active_idx]["state"] = "done"
        milestones[active_idx]["time"] = short_now
        next_idx = next(
            (i for i in range(active_idx + 1, len(milestones)) if milestones[i].get("state") == "upcoming"),
            None,
        )
        if next_idx is None:
            shipment.milestones = milestones
            return deliver_shipment(db, shipment, commit=commit)
        milestones[next_idx]["state"] = "active"
        milestones[next_idx]["time"] = f"Live · {short_now}"
        shipment.milestones = milestones

    shipment.sla_remaining_hrs = max(2, int(shipment.sla_remaining_hrs or 12) - 5)
    if shipment.risk_score > 18 and shipment.status == "In Transit":
        shipment.risk_score = max(12, shipment.risk_score - 3)

    if commit:
        db.commit()
        db.refresh(shipment)
    return shipment


def tick_fleet_telemetry(db: Session) -> dict[str, Any]:
    """Advance active shipments step-by-step and refresh European hub dwell telemetry."""
    hubs = db.query(Hub).all()
    for idx, hub in enumerate(hubs):
        # Smooth realistic congestion fluctuation (-0.4h to +0.5h bounded)
        delta = 0.4 if (idx + int(datetime.now().second // 5)) % 2 == 0 else -0.3
        next_dwell = round(max(1.8, min(22.5, float(hub.dwell_hrs) + delta)), 1)
        hub.dwell_hrs = next_dwell
        if next_dwell >= 16.0:
            hub.status = "congested"
        elif next_dwell >= 10.0:
            hub.status = "watch"
        else:
            hub.status = "normal"

    active = [s for s in db.query(Shipment).all() if s.status != "Delivered"]

    def _progress_ratio(shp: Shipment) -> float:
        ms = shp.milestones or []
        if not ms:
            return 1.0
        done = sum(1 for m in ms if m.get("state") == "done")
        return done / len(ms)

    # Advance up to 2 least-progressed active shipments per tick so routes step visibly
    targets = sorted(active, key=_progress_ratio)[:2]
    advanced_ids: list[str] = []
    delivered_ids: list[str] = []

    for shp in targets:
        advance_shipment_progress(db, shp, commit=False)
        advanced_ids.append(shp.id)
        if shp.status == "Delivered":
            delivered_ids.append(shp.id)

    db.commit()
    return {
        "advancedIds": advanced_ids,
        "deliveredIds": delivered_ids,
    }
