from contextlib import asynccontextmanager
from datetime import datetime
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from .config import settings
from .database import (
    Base,
    SessionLocal,
    engine,
    ensure_pgvector_extension,
    ensure_shipment_inventory_columns,
    get_db,
)
from .models import (
    EscalationLog,
    ExceptionRecord,
    Hub,
    InventoryItem,
    KnowledgeDocument,
    PurchaseOrder,
    Shipment,
    User,
)
from .schemas import (
    AuthResponseOut,
    CopilotChatOut,
    CopilotChatRequest,
    CopilotIngestOut,
    CopilotSessionOut,
    CopilotStatusOut,
    DemoResetOut,
    EscalateRequest,
    EscalationLogOut,
    EscalationStatusOut,
    ExceptionCreateRequest,
    ExceptionOut,
    ForecastSimulateOut,
    ForecastSimulateRequest,
    HubOut,
    InventoryCreateRequest,
    InventoryOut,
    KnowledgeOut,
    LoginRequest,
    MitigateRequest,
    NlpModelInfoOut,
    NlpParseOut,
    NlpParseRequest,
    PoActionOut,
    PoNotificationStatusOut,
    PurchaseOrderOut,
    RiskModelInfoOut,
    RiskSimulateOut,
    RiskSimulateRequest,
    RoadCorridorOut,
    ShipmentCreateRequest,
    ShipmentCsvImportOut,
    ShipmentCsvImportRequest,
    ShipmentOut,
    SignupRequest,
    TelemetryTickOut,
    UserOut,
)
from .seed import reset_demo_data, seed_database
from .services.auth_service import (
    authenticate_user,
    create_access_token,
    get_current_user,
    register_user,
    serialize_user,
)
from .services.chat_service import (
    dispatch_escalation_webhook,
    get_escalation_status,
)
from .services.forecast_service import (
    compute_sku_forecast,
    get_forecast_model_metadata,
)
from .services.nlp_service import (
    extract_exception_entities,
    get_nlp_metadata,
    parse_search_query,
)
from .services.inventory_service import (
    compute_inbound_summary,
    create_inventory_item,
    find_hub_for_warehouse,
    receive_stock,
    recalculate_sku,
    transfer_stock,
)
from .services.mitigation_service import generate_mitigations
from .services.po_service import (
    format_po_number,
    get_po_notification_status,
    send_po_slack_notification,
    serialize_po,
)
from .services.rag_service import (
    answer_copilot_query,
    clear_copilot_session,
    get_copilot_session,
    get_copilot_status,
    ingest_knowledge_embeddings,
    invalidate_rag_cache,
    match_playbook_for_incident,
)
from .services.risk_service import (
    STRESS_WEATHER_SIGNALS,
    apply_mitigation_to_features,
    extract_features,
    get_model_metadata,
    score_features,
)
from .services.route_service import get_active_road_corridors
from .services.shipment_service import (
    advance_shipment_progress,
    create_scored_shipment,
    deliver_shipment,
    import_shipments_from_csv,
    tick_fleet_telemetry,
)
from .services.weather_service import (
    get_shipment_live_weather,
    list_europe_hub_weather,
    openweather_configured,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_pgvector_extension()
    Base.metadata.create_all(bind=engine)
    ensure_shipment_inventory_columns()
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield
    engine.dispose()


app = FastAPI(
    title="Meridian Tower Control API",
    version="0.1.0",
    description="US Retail & E-Commerce Supply Chain Control Tower backend (FastAPI + PostgreSQL/pgvector).",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    max_age=3600,
)


def _serialize_hub(h: Hub) -> HubOut:
    return HubOut(
        id=h.id,
        name=h.name,
        short=h.short,
        x=h.x,
        y=h.y,
        status=h.status,
        dwellHrs=h.dwell_hrs,
    )


def _serialize_shipment(s: Shipment) -> ShipmentOut:
    return ShipmentOut(
        id=s.id,
        orderRef=s.order_ref,
        cargo=s.cargo,
        category=s.category,
        mode=s.mode,
        carrier=s.carrier,
        originId=s.origin_id,
        origin=s.origin,
        destId=s.dest_id,
        destination=s.destination,
        status=s.status,
        riskScore=s.risk_score,
        confidence=s.confidence,
        valueEur=s.value_eur,
        sku=s.sku,
        quantity=s.quantity,
        inventoryApplied=bool(s.inventory_applied),
        plannedEta=s.planned_eta,
        predictedEta=s.predicted_eta,
        delayHours=s.delay_hours,
        slaRemainingHrs=s.sla_remaining_hrs,
        temperature=s.temperature,
        weatherSignal=s.weather_signal,
        aiSummary=s.ai_summary,
        riskDrivers=s.risk_drivers or [],
        mitigations=s.mitigations or [],
        milestones=s.milestones or [],
    )


def _serialize_inventory(
    i: InventoryItem,
    shipments: list[Shipment] | None = None,
) -> InventoryOut:
    inbound = compute_inbound_summary(i.sku, shipments) if shipments is not None else {"inboundQty": 0, "inboundDelayedQty": 0}
    return InventoryOut(
        sku=i.sku,
        name=i.name,
        warehouse=i.warehouse,
        category=i.category,
        currentStock=i.current_stock,
        safetyStock=i.safety_stock,
        reorderPoint=i.reorder_point,
        dailyBurn=i.daily_burn,
        leadTimeDays=i.lead_time_days,
        unitCost=i.unit_cost,
        recommendedReorder=i.recommended_reorder,
        supplier=i.supplier,
        status=i.status,
        stockoutInDays=i.stockout_in_days,
        aiConfidence=i.ai_confidence,
        poDrafted=i.po_drafted,
        inboundQty=inbound["inboundQty"],
        inboundDelayedQty=inbound["inboundDelayedQty"],
        forecastNote=i.forecast_note,
        series=i.series or [],
    )


def _serialize_exception(
    e: ExceptionRecord,
    last_delivery_mode: str | None = None,
    last_delivery_detail: str | None = None,
) -> ExceptionOut:
    return ExceptionOut(
        id=e.id,
        shipmentId=e.shipment_id,
        title=e.title,
        severity=e.severity,
        status=e.status,
        slaTimer=e.sla_timer,
        detectedAt=e.detected_at,
        nlpEntities=e.nlp_entities or [],
        description=e.description,
        ragActions=e.rag_actions or [],
        chatChannel=e.chat_channel,
        escalated=e.escalated,
        escalatedAt=e.escalated_at,
        defaultChatMessage=e.default_chat_message,
        lastDeliveryMode=last_delivery_mode,
        lastDeliveryDetail=last_delivery_detail,
    )


@app.get("/")
def root():
    return {
        "service": "Meridian Tower Control API",
        "status": "running",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "region": "US",
        "database": "sqlite" if settings.database_url.startswith("sqlite") else "postgresql",
    }


@app.post("/api/auth/signup", response_model=AuthResponseOut)
def auth_signup(payload: SignupRequest, db: Session = Depends(get_db)):
    try:
        user = register_user(
            db,
            full_name=payload.fullName,
            email=payload.email,
            password=payload.password,
            role=payload.role,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return AuthResponseOut(
        token=create_access_token(user),
        user=UserOut(**serialize_user(user)),
    )


@app.post("/api/auth/login", response_model=AuthResponseOut)
def auth_login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = authenticate_user(db, payload.email, payload.password)
    return AuthResponseOut(
        token=create_access_token(user),
        user=UserOut(**serialize_user(user)),
    )


@app.get("/api/auth/me", response_model=UserOut)
def auth_me(current_user: User = Depends(get_current_user)):
    return UserOut(**serialize_user(current_user))


@app.get("/api/hubs", response_model=list[HubOut])
def list_hubs(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return [_serialize_hub(h) for h in db.query(Hub).all()]


@app.get("/api/shipments", response_model=list[ShipmentOut])
def list_shipments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return [_serialize_shipment(s) for s in db.query(Shipment).all()]


@app.post("/api/shipments", response_model=ShipmentOut)
def create_shipment(
    payload: ShipmentCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        shipment = create_scored_shipment(db, payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    invalidate_rag_cache()
    return _serialize_shipment(shipment)


@app.post("/api/shipments/import-csv", response_model=ShipmentCsvImportOut)
def import_shipments_csv(
    payload: ShipmentCsvImportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        result = import_shipments_from_csv(db, payload.csvText)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    invalidate_rag_cache()
    created_out = [_serialize_shipment(s) for s in result["created"]]
    return ShipmentCsvImportOut(
        imported=len(created_out),
        skipped=len(result["errors"]),
        shipments=created_out,
        errors=result["errors"],
    )


@app.post("/api/shipments/{shipment_id}/mitigate", response_model=ShipmentOut)
def approve_mitigation(
    shipment_id: str,
    payload: MitigateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    shipment = db.query(Shipment).filter(Shipment.id == shipment_id).first()
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found")

    chosen = next(
        (m for m in (shipment.mitigations or []) if m.get("id") == payload.mitigationId),
        None,
    )
    if not chosen:
        raise HTTPException(status_code=400, detail="Mitigation option not found")

    origin_hub = db.query(Hub).filter(Hub.id == shipment.origin_id).first()
    base_feats = extract_features(shipment, origin_hub)
    sim_feats = apply_mitigation_to_features(base_feats, chosen)
    sim_score = score_features(sim_feats)

    transfer_note = ""
    tmeta = chosen.get("transferMeta")
    if isinstance(tmeta, dict) and tmeta.get("fromSku") and int(tmeta.get("quantity") or 0) > 0:
        from_item = db.query(InventoryItem).filter(InventoryItem.sku == tmeta["fromSku"]).first()
        to_sku = tmeta.get("toSku") or shipment.sku
        to_item = (
            db.query(InventoryItem).filter(InventoryItem.sku == to_sku).first()
            if to_sku
            else None
        )
        if not from_item:
            raise HTTPException(status_code=400, detail=f"Source SKU '{tmeta['fromSku']}' not found")
        try:
            transfer_stock(
                db,
                from_item=from_item,
                to_item=to_item,
                qty=int(tmeta["quantity"]),
                shipments=db.query(Shipment).all(),
            )
            dest_note = f" → {to_item.sku} ({to_item.warehouse})" if to_item and to_item.sku != from_item.sku else ""
            transfer_note = f" Moved {tmeta['quantity']} units from {from_item.sku}{dest_note}."
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    shipment.status = "Mitigated"
    shipment.risk_score = sim_score["riskScore"]
    shipment.confidence = sim_score["confidence"]
    shipment.risk_drivers = sim_score["riskDrivers"]
    shipment.predicted_eta = chosen["newPredictedEta"]
    shipment.delay_hours = 0.0
    shipment.ai_summary = (
        f"Mitigation approved: {chosen['label']}. "
        f"Predicted ETA updated to {chosen['newPredictedEta']}.{transfer_note}"
    )
    shipment.mitigations = []
    db.commit()
    invalidate_rag_cache()
    db.refresh(shipment)
    return _serialize_shipment(shipment)


@app.post("/api/shipments/{shipment_id}/advance", response_model=ShipmentOut)
def advance_shipment(
    shipment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    shipment = db.query(Shipment).filter(Shipment.id == shipment_id).first()
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found")
    updated = advance_shipment_progress(db, shipment)
    invalidate_rag_cache()
    return _serialize_shipment(updated)


@app.post("/api/shipments/{shipment_id}/deliver", response_model=ShipmentOut)
def mark_shipment_delivered(
    shipment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    shipment = db.query(Shipment).filter(Shipment.id == shipment_id).first()
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found")
    updated = deliver_shipment(db, shipment)
    invalidate_rag_cache()
    return _serialize_shipment(updated)


@app.get("/api/routes/europe", response_model=list[RoadCorridorOut])
def europe_road_routes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    shipments = db.query(Shipment).all()
    return [RoadCorridorOut(**c) for c in get_active_road_corridors(shipments)]


@app.post("/api/telemetry/tick", response_model=TelemetryTickOut)
def telemetry_tick(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = tick_fleet_telemetry(db)
    invalidate_rag_cache()
    all_shipments = db.query(Shipment).all()
    items_by_sku = {i.sku: i for i in db.query(InventoryItem).all()}
    orders = db.query(PurchaseOrder).order_by(PurchaseOrder.id.desc()).all()
    return TelemetryTickOut(
        hubs=[_serialize_hub(h) for h in db.query(Hub).all()],
        shipments=[_serialize_shipment(s) for s in all_shipments],
        inventory=[_serialize_inventory(i, shipments=all_shipments) for i in items_by_sku.values()],
        purchaseOrders=[PurchaseOrderOut(**serialize_po(po, items_by_sku.get(po.sku))) for po in orders],
        advancedIds=res["advancedIds"],
        deliveredIds=res["deliveredIds"],
    )


@app.post("/api/demo/reset", response_model=DemoResetOut)
def demo_reset(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    reset_demo_data(db, preserve_users=True)
    invalidate_rag_cache()
    items_by_sku = {i.sku: i for i in db.query(InventoryItem).all()}
    orders = db.query(PurchaseOrder).order_by(PurchaseOrder.id.desc()).all()
    return DemoResetOut(
        hubs=[_serialize_hub(h) for h in db.query(Hub).all()],
        shipments=[_serialize_shipment(s) for s in db.query(Shipment).all()],
        inventory=[_serialize_inventory(i) for i in db.query(InventoryItem).all()],
        exceptions=[_serialize_exception(e) for e in db.query(ExceptionRecord).all()],
        purchaseOrders=[PurchaseOrderOut(**serialize_po(po, items_by_sku.get(po.sku))) for po in orders],
    )


@app.get("/api/inventory", response_model=list[InventoryOut])
def list_inventory(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    shipments = db.query(Shipment).all()
    return [_serialize_inventory(i, shipments=shipments) for i in db.query(InventoryItem).all()]


@app.post("/api/inventory", response_model=InventoryOut)
def create_inventory(
    payload: InventoryCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        item = create_inventory_item(db, payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    invalidate_rag_cache()
    return _serialize_inventory(item, shipments=db.query(Shipment).all())


@app.get("/api/inventory/model-info", response_model=RiskModelInfoOut)
def inventory_model_info(current_user: User = Depends(get_current_user)):
    return RiskModelInfoOut(**get_forecast_model_metadata())


@app.post("/api/inventory/forecast-all", response_model=list[InventoryOut])
def forecast_all_inventory(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    shipments = db.query(Shipment).all()
    items = db.query(InventoryItem).all()
    for item in items:
        recalculate_sku(db, item, shipments=shipments, demand_multiplier=1.0)
    db.commit()
    invalidate_rag_cache()
    return [_serialize_inventory(i, shipments=shipments) for i in db.query(InventoryItem).all()]


@app.post("/api/inventory/{sku}/simulate", response_model=ForecastSimulateOut)
def simulate_inventory_demand(
    sku: str,
    payload: ForecastSimulateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = db.query(InventoryItem).filter(InventoryItem.sku == sku).first()
    if not item:
        raise HTTPException(status_code=404, detail="SKU not found")
    shipments = db.query(Shipment).all()
    fc = compute_sku_forecast(
        item,
        shipments=shipments,
        demand_multiplier=payload.demandMultiplier,
    )
    return ForecastSimulateOut(**fc)


@app.post("/api/inventory/{sku}/draft-po", response_model=InventoryOut)
def draft_purchase_order(
    sku: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = db.query(InventoryItem).filter(InventoryItem.sku == sku).first()
    if not item:
        raise HTTPException(status_code=404, detail="SKU not found")

    if not item.po_drafted and item.recommended_reorder > 0:
        item.po_drafted = True
        db.add(
            PurchaseOrder(
                sku=item.sku,
                supplier=item.supplier,
                quantity=item.recommended_reorder,
                total_eur=item.recommended_reorder * item.unit_cost,
                status="Drafted",
            )
        )
        db.commit()
        invalidate_rag_cache()
        db.refresh(item)
    return _serialize_inventory(item, shipments=db.query(Shipment).all())


@app.get("/api/purchase-orders", response_model=list[PurchaseOrderOut])
def list_purchase_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items_by_sku = {i.sku: i for i in db.query(InventoryItem).all()}
    orders = db.query(PurchaseOrder).order_by(PurchaseOrder.id.desc()).all()
    return [PurchaseOrderOut(**serialize_po(po, items_by_sku.get(po.sku))) for po in orders]


@app.get("/api/purchase-orders/notification-status", response_model=PoNotificationStatusOut)
def purchase_order_notification_status(current_user: User = Depends(get_current_user)):
    return PoNotificationStatusOut(**get_po_notification_status())


@app.post("/api/purchase-orders/{po_id}/send", response_model=PoActionOut)
def send_purchase_order(
    po_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase Order not found")
    if po.status == "Received":
        raise HTTPException(status_code=400, detail="Purchase Order has already been received")

    item = db.query(InventoryItem).filter(InventoryItem.sku == po.sku).first()
    po.status = "Ordered"
    db.commit()
    db.refresh(po)

    # Auto-create a linked inbound shipment when sending PO to supplier
    spawned_shipment = None
    po_num = format_po_number(po.id)
    existing_shp = (
        db.query(Shipment)
        .filter(Shipment.order_ref == po_num, Shipment.sku == po.sku)
        .first()
    )
    if existing_shp is None and item is not None:
        hubs = db.query(Hub).all()
        dest_hub = find_hub_for_warehouse(item.warehouse, hubs)
        if dest_hub:
            # Pick a distinct supplier origin hub (lowest-dwell non-dest hub)
            origin_hub = min(
                [h for h in hubs if h.id != dest_hub.id],
                key=lambda h: float(h.dwell_hrs or 0.0),
                default=dest_hub,
            )
            if origin_hub.id != dest_hub.id:
                try:
                    eta_str = (datetime.now() + __import__("datetime").timedelta(days=max(2, item.lead_time_days))).strftime("%Y-%m-%d %H:%M")
                    spawned_shipment = create_scored_shipment(
                        db,
                        {
                            "cargo": f"{item.name} (PO Replenishment)",
                            "category": item.category,
                            "mode": "Road",
                            "carrier": "UPS Freight",
                            "originId": origin_hub.id,
                            "destId": dest_hub.id,
                            "plannedEta": eta_str,
                            "valueEur": max(100, int(po.total_eur)),
                            "sku": item.sku,
                            "quantity": int(po.quantity),
                            "temperature": "Room Temp (18°C)",
                            "slaRemainingHrs": max(24, int(item.lead_time_days) * 24),
                            "orderRef": po_num,
                        },
                    )
                except Exception as exc:
                    print(f"[PO Shipment Spawn Warning] {po_num}: {exc}")

    slack_res = send_po_slack_notification(
        po, item, triggered_by=current_user.full_name, event_type="ordered"
    )
    invalidate_rag_cache()

    detail = (
        f"{po_num} ordered"
        + (f" · created inbound {spawned_shipment.id} (+{po.quantity} {po.sku})" if spawned_shipment else "")
        + (f" · Slack sent" if slack_res["sent"] else "")
    )

    all_shipments = db.query(Shipment).all()
    return PoActionOut(
        po=PurchaseOrderOut(**serialize_po(po, item)),
        inventoryItem=_serialize_inventory(item, shipments=all_shipments) if item else None,
        shipment=_serialize_shipment(spawned_shipment) if spawned_shipment else None,
        slackSent=slack_res["sent"],
        detail=detail,
    )


@app.post("/api/purchase-orders/{po_id}/receive", response_model=PoActionOut)
def receive_purchase_order(
    po_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase Order not found")
    if po.status == "Received":
        raise HTTPException(status_code=400, detail="Purchase Order already received")

    po.status = "Received"
    po_num = format_po_number(po.id)
    linked_shp = (
        db.query(Shipment)
        .filter(Shipment.order_ref == po_num, Shipment.sku == po.sku)
        .first()
    )
    already_applied = bool(linked_shp and linked_shp.inventory_applied)

    item = db.query(InventoryItem).filter(InventoryItem.sku == po.sku).first()
    all_shipments = db.query(Shipment).all()
    if linked_shp and linked_shp.status != "Delivered":
        linked_shp.inventory_applied = True
        deliver_shipment(db, linked_shp, commit=False)
        all_shipments = db.query(Shipment).all()

    if item and not already_applied:
        receive_stock(db, item, po.quantity, shipments=all_shipments)
    elif item:
        recalculate_sku(db, item, shipments=all_shipments)

    db.commit()
    db.refresh(po)
    if item:
        db.refresh(item)
    if linked_shp:
        db.refresh(linked_shp)

    slack_res = send_po_slack_notification(
        po, item, triggered_by=current_user.full_name, event_type="received"
    )
    invalidate_rag_cache()

    detail = (
        f"Received +{po.quantity} units of {po.sku}; warehouse stock updated to {item.current_stock} ({item.status})"
        if item
        else f"Marked {po.id} Received"
    )
    if linked_shp:
        detail += f" · {linked_shp.id} closed"
    if slack_res["sent"]:
        detail += " · Slack confirmed"

    return PoActionOut(
        po=PurchaseOrderOut(**serialize_po(po, item)),
        inventoryItem=_serialize_inventory(item, shipments=all_shipments) if item else None,
        shipment=_serialize_shipment(linked_shp) if linked_shp else None,
        slackSent=slack_res["sent"],
        detail=detail,
    )


@app.get("/api/exceptions", response_model=list[ExceptionOut])
def list_exceptions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    logs = db.query(EscalationLog).order_by(EscalationLog.id.desc()).all()
    latest_by_exc: dict[str, EscalationLog] = {}
    for lg in logs:
        if lg.exception_id not in latest_by_exc:
            latest_by_exc[lg.exception_id] = lg
    return [
        _serialize_exception(
            e,
            last_delivery_mode=latest_by_exc[e.id].delivery_mode
            if e.id in latest_by_exc
            else None,
        )
        for e in db.query(ExceptionRecord).all()
    ]


@app.post("/api/exceptions", response_model=ExceptionOut)
def create_exception_with_nlp(
    payload: ExceptionCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    nlp_res = extract_exception_entities(
        f"{payload.shipmentId}. {payload.title}. {payload.description}"
    )
    existing_count = db.query(ExceptionRecord).count()
    new_id = f"EXC-{305 + existing_count}"
    now_est = datetime.now().strftime("Today, %H:%M EST")
    record = ExceptionRecord(
        id=new_id,
        shipment_id=payload.shipmentId.strip(),
        title=payload.title.strip(),
        severity=nlp_res["severity"],
        status="Open",
        sla_timer="12h 00m left" if nlp_res["severity"] == "Critical" else "24h 00m left",
        detected_at=now_est,
        nlp_entities=nlp_res["entities"],
        description=payload.description.strip(),
        rag_actions=match_playbook_for_incident(
            db, f"{payload.shipmentId}. {payload.title}. {payload.description}"
        ),
        chat_channel=payload.chatChannel.strip() or "#ops-us-alerts",
        escalated=False,
        escalated_at=None,
        default_chat_message=f"[{payload.shipmentId.strip()}] {payload.title.strip()} — {payload.description.strip()}",
    )
    db.add(record)
    db.commit()
    invalidate_rag_cache()
    db.refresh(record)
    return _serialize_exception(record)


@app.post("/api/exceptions/retag-all", response_model=list[ExceptionOut])
def retag_exceptions_with_nlp(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    records = db.query(ExceptionRecord).all()
    for exc in records:
        res = extract_exception_entities(f"{exc.shipment_id}. {exc.title}. {exc.description}")
        exc.nlp_entities = res["entities"]
    db.commit()
    invalidate_rag_cache()
    return [_serialize_exception(e) for e in db.query(ExceptionRecord).all()]


@app.get("/api/nlp/model-info", response_model=NlpModelInfoOut)
def nlp_model_info(current_user: User = Depends(get_current_user)):
    return NlpModelInfoOut(**get_nlp_metadata())


@app.post("/api/nlp/parse-query", response_model=NlpParseOut)
def nlp_parse_query(
    payload: NlpParseRequest,
    current_user: User = Depends(get_current_user),
):
    return NlpParseOut(**parse_search_query(payload.query))


@app.post("/api/exceptions/{exception_id}/resolve", response_model=ExceptionOut)
def resolve_exception(
    exception_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    exc = db.query(ExceptionRecord).filter(ExceptionRecord.id == exception_id).first()
    if not exc:
        raise HTTPException(status_code=404, detail="Exception not found")

    exc.status = "Resolved"
    exc.sla_timer = "Closed"
    db.commit()
    invalidate_rag_cache()
    db.refresh(exc)
    return _serialize_exception(exc)


@app.get("/api/escalations/status", response_model=EscalationStatusOut)
def escalation_status(current_user: User = Depends(get_current_user)):
    return EscalationStatusOut(**get_escalation_status())


@app.get("/api/exceptions/{exception_id}/logs", response_model=list[EscalationLogOut])
def list_exception_logs(
    exception_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(EscalationLog)
        .filter(EscalationLog.exception_id == exception_id)
        .order_by(EscalationLog.id.desc())
        .limit(20)
        .all()
    )
    return [
        EscalationLogOut(
            id=r.id,
            exceptionId=r.exception_id,
            channel=r.channel,
            message=r.message,
            deliveryMode=r.delivery_mode,
            createdAt=r.created_at.strftime("%b %d, %H:%M UTC"),
        )
        for r in rows
    ]


@app.post("/api/exceptions/{exception_id}/escalate", response_model=ExceptionOut)
def escalate_exception(
    exception_id: str,
    payload: EscalateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    exc = db.query(ExceptionRecord).filter(ExceptionRecord.id == exception_id).first()
    if not exc:
        raise HTTPException(status_code=404, detail="Exception not found")

    delivery = dispatch_escalation_webhook(
        exc,
        payload.message,
        triggered_by=current_user.full_name,
    )
    timestamp = datetime.now().strftime("Today, %H:%M EST")
    exc.escalated = True
    exc.escalated_at = timestamp
    exc.default_chat_message = payload.message

    db.add(
        EscalationLog(
            exception_id=exc.id,
            channel=exc.chat_channel,
            message=payload.message,
            delivery_mode=delivery["deliveryMode"],
        )
    )
    db.commit()
    invalidate_rag_cache()
    db.refresh(exc)
    return _serialize_exception(
        exc,
        last_delivery_mode=delivery["deliveryMode"],
        last_delivery_detail=delivery["detail"],
    )


@app.get("/api/knowledge", response_model=list[KnowledgeOut])
def list_knowledge(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    docs = db.query(KnowledgeDocument).all()
    return [KnowledgeOut(id=d.id, title=d.title, excerpt=d.excerpt) for d in docs]


@app.get("/api/copilot/status", response_model=CopilotStatusOut)
def copilot_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return CopilotStatusOut(**get_copilot_status(db))


@app.post("/api/copilot/ingest", response_model=CopilotIngestOut)
def copilot_ingest(
    force: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = ingest_knowledge_embeddings(db, force=force)
    invalidate_rag_cache()
    return CopilotIngestOut(**res)


@app.get("/api/copilot/session/{session_id}", response_model=CopilotSessionOut)
def copilot_get_session(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return CopilotSessionOut(**get_copilot_session(db, session_id))


@app.delete("/api/copilot/session/{session_id}", response_model=CopilotSessionOut)
def copilot_clear_session(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return CopilotSessionOut(**clear_copilot_session(db, session_id))


@app.post("/api/copilot/chat", response_model=CopilotChatOut)
def copilot_chat(
    payload: CopilotChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return CopilotChatOut(
        **answer_copilot_query(
            db,
            payload.question,
            history=payload.history,
            session_id=payload.sessionId,
        )
    )


@app.get("/api/weather/europe")
def europe_weather(current_user: User = Depends(get_current_user)):
    return list_europe_hub_weather()


@app.get("/api/risk/model-info", response_model=RiskModelInfoOut)
def risk_model_info(current_user: User = Depends(get_current_user)):
    meta = get_model_metadata()
    return RiskModelInfoOut(**meta)


@app.post("/api/risk/score-all", response_model=list[ShipmentOut])
def rescore_all_shipments(
    weatherMode: str = "live",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    hubs_by_id = {h.id: h for h in db.query(Hub).all()}
    shipments = db.query(Shipment).all()
    use_live = weatherMode == "live" and openweather_configured()

    for shp in shipments:
        if shp.status in ("Delivered", "Mitigated"):
            continue
        weather_override = None
        if use_live:
            try:
                live = get_shipment_live_weather(shp)
                if live:
                    weather_override = live["severity"]
                    shp.weather_signal = live["signalText"]
            except Exception as exc:
                print(f"[OpenWeather Error] {shp.id}: {type(exc).__name__}: {exc}")
        elif weatherMode == "stress" and shp.id in STRESS_WEATHER_SIGNALS:
            shp.weather_signal = STRESS_WEATHER_SIGNALS[shp.id]

        origin_hub = hubs_by_id.get(shp.origin_id)
        feats = extract_features(
            shp,
            origin_hub,
            weather_override=weather_override,
        )
        result = score_features(feats)
        shp.risk_score = result["riskScore"]
        shp.confidence = result["confidence"]
        shp.risk_drivers = result["riskDrivers"]
        shp.mitigations = generate_mitigations(
            db=db,
            shipment=shp,
            features=feats,
            risk_score=result["riskScore"],
            origin_hub=origin_hub,
            drivers=result["riskDrivers"],
        )
    db.commit()
    invalidate_rag_cache()
    return [_serialize_shipment(s) for s in db.query(Shipment).all()]


@app.post("/api/shipments/{shipment_id}/mitigations/refresh", response_model=ShipmentOut)
def refresh_shipment_mitigations(
    shipment_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    shp = db.query(Shipment).filter(Shipment.id == shipment_id).first()
    if not shp:
        raise HTTPException(status_code=404, detail="Shipment not found")
    if shp.status in ("Delivered", "Mitigated"):
        return _serialize_shipment(shp)

    origin_hub = db.query(Hub).filter(Hub.id == shp.origin_id).first()
    feats = extract_features(shp, origin_hub)
    result = score_features(feats)
    shp.risk_score = result["riskScore"]
    shp.confidence = result["confidence"]
    shp.risk_drivers = result["riskDrivers"]
    shp.mitigations = generate_mitigations(
        db=db,
        shipment=shp,
        features=feats,
        risk_score=result["riskScore"],
        origin_hub=origin_hub,
        drivers=result["riskDrivers"],
    )
    db.commit()
    invalidate_rag_cache()
    db.refresh(shp)
    return _serialize_shipment(shp)


@app.post("/api/risk/simulate", response_model=RiskSimulateOut)
def simulate_risk_mitigation(
    payload: RiskSimulateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    shp = db.query(Shipment).filter(Shipment.id == payload.shipmentId).first()
    if not shp:
        raise HTTPException(status_code=404, detail="Shipment not found")

    chosen = next(
        (m for m in (shp.mitigations or []) if m.get("id") == payload.mitigationId),
        None,
    )
    if not chosen:
        raise HTTPException(status_code=400, detail="Mitigation option not found")

    origin_hub = db.query(Hub).filter(Hub.id == shp.origin_id).first()
    base_feats = extract_features(shp, origin_hub)
    sim_feats = apply_mitigation_to_features(base_feats, chosen)
    sim_score = score_features(sim_feats)
    meta = get_model_metadata()

    return RiskSimulateOut(
        shipmentId=shp.id,
        mitigationId=chosen["id"],
        originalRiskScore=shp.risk_score,
        simulatedRiskScore=sim_score["riskScore"],
        deltaRisk=sim_score["riskScore"] - shp.risk_score,
        confidence=sim_score["confidence"],
        simulatedEta=chosen["newPredictedEta"],
        etaDelta=chosen["etaDelta"],
        costDelta=chosen["costDelta"],
        simulatedDrivers=sim_score["riskDrivers"],
        modelVersion=meta["modelVersion"],
    )
