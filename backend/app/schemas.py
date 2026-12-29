from typing import Any, Optional
from pydantic import BaseModel, Field


class HubOut(BaseModel):
    id: str
    name: str
    short: str
    x: int
    y: int
    status: str
    dwellHrs: float


class ShipmentOut(BaseModel):
    id: str
    orderRef: str
    cargo: str
    category: str
    mode: str
    carrier: str
    originId: str
    origin: str
    destId: str
    destination: str
    status: str
    riskScore: int
    confidence: int
    valueEur: int
    sku: Optional[str] = None
    quantity: Optional[int] = None
    inventoryApplied: bool = False
    plannedEta: str
    predictedEta: str
    delayHours: float
    slaRemainingHrs: int
    temperature: str
    weatherSignal: str
    aiSummary: str
    riskDrivers: list[dict[str, Any]]
    mitigations: list[dict[str, Any]]
    milestones: list[dict[str, Any]]


class MitigateRequest(BaseModel):
    mitigationId: str = Field(..., min_length=1)


class ShipmentCreateRequest(BaseModel):
    cargo: str = Field(..., min_length=2, max_length=120)
    category: str = Field("Electronics", min_length=2, max_length=60)
    mode: str = Field("Road", pattern="^(Road|Ocean|Air)$")
    carrier: str = Field(..., min_length=2, max_length=80)
    originId: str = Field(..., min_length=3, max_length=20)
    destId: str = Field(..., min_length=3, max_length=20)
    plannedEta: str = Field(..., min_length=3, max_length=40)
    valueEur: int = Field(50000, ge=100)
    sku: Optional[str] = None
    quantity: Optional[int] = Field(None, ge=1, le=100000)
    temperature: str = Field("Room Temp (18°C)", min_length=2, max_length=60)
    slaRemainingHrs: int = Field(36, ge=1, le=720)
    orderRef: Optional[str] = None


class ShipmentCsvImportRequest(BaseModel):
    csvText: str = Field(..., min_length=5)


class ShipmentCsvImportOut(BaseModel):
    imported: int
    skipped: int
    shipments: list[ShipmentOut]
    errors: list[str]


class InventoryOut(BaseModel):
    sku: str
    name: str
    warehouse: str
    category: str
    currentStock: int
    safetyStock: int
    reorderPoint: int
    dailyBurn: int
    leadTimeDays: int
    unitCost: int
    recommendedReorder: int
    supplier: str
    status: str
    stockoutInDays: float
    aiConfidence: int
    poDrafted: bool
    inboundQty: int = 0
    inboundDelayedQty: int = 0
    forecastNote: str
    series: list[dict[str, Any]]


class InventoryCreateRequest(BaseModel):
    sku: Optional[str] = Field(None, max_length=30)
    name: str = Field(..., min_length=2, max_length=120)
    warehouse: str = Field(..., min_length=2, max_length=80)
    category: str = Field("Electronics", min_length=2, max_length=60)
    supplier: str = Field(..., min_length=2, max_length=120)
    currentStock: int = Field(..., ge=0, le=1000000)
    safetyStock: int = Field(..., ge=0, le=1000000)
    reorderPoint: Optional[int] = Field(None, ge=0, le=1000000)
    dailyBurn: int = Field(..., ge=1, le=100000)
    leadTimeDays: int = Field(5, ge=1, le=120)
    unitCost: int = Field(..., ge=1, le=1000000)


class ExceptionOut(BaseModel):
    id: str
    shipmentId: str
    title: str
    severity: str
    status: str
    slaTimer: str
    detectedAt: str
    nlpEntities: list[str]
    description: str
    ragActions: list[dict[str, Any]]
    chatChannel: str
    escalated: bool
    escalatedAt: Optional[str] = None
    defaultChatMessage: str
    lastDeliveryMode: Optional[str] = None
    lastDeliveryDetail: Optional[str] = None


class EscalateRequest(BaseModel):
    message: str = Field(..., min_length=1)


class EscalationStatusOut(BaseModel):
    configured: bool
    provider: str
    label: str


class EscalationLogOut(BaseModel):
    id: int
    exceptionId: str
    channel: str
    message: str
    deliveryMode: str
    createdAt: str


class KnowledgeOut(BaseModel):
    id: str
    title: str
    excerpt: str


class RiskModelInfoOut(BaseModel):
    modelVersion: str
    features: list[str]
    metrics: dict[str, Any]


class RiskSimulateRequest(BaseModel):
    shipmentId: str = Field(..., min_length=1)
    mitigationId: str = Field(..., min_length=1)


class RiskSimulateOut(BaseModel):
    shipmentId: str
    mitigationId: str
    originalRiskScore: int
    simulatedRiskScore: int
    deltaRisk: int
    confidence: int
    simulatedEta: str
    etaDelta: str
    costDelta: str
    simulatedDrivers: list[dict[str, Any]]
    modelVersion: str


class ForecastSimulateRequest(BaseModel):
    demandMultiplier: float = Field(1.0, ge=0.5, le=2.0)


class ForecastSimulateOut(BaseModel):
    sku: str
    dailyBurn: int
    stockoutInDays: float
    status: str
    recommendedReorder: int
    aiConfidence: int
    forecastNote: str
    series: list[dict[str, Any]]
    modelVersion: str


class NlpModelInfoOut(BaseModel):
    modelName: str
    pipeline: list[str]
    customPatterns: int


class NlpParseRequest(BaseModel):
    query: str


class NlpParseOut(BaseModel):
    query: str
    intent: str
    suggestedTab: Optional[str] = None
    badges: list[str]
    entities: list[dict[str, str]]
    searchTokens: list[str]
    modelName: str


class ExceptionCreateRequest(BaseModel):
    shipmentId: str = Field(..., min_length=1)
    title: str = Field(..., min_length=3)
    description: str = Field(..., min_length=5)
    chatChannel: str = "#ops-us-alerts"


class CopilotStatusOut(BaseModel):
    openaiConfigured: bool
    providers: dict[str, bool] = {}
    pgvectorEnabled: bool
    docsCount: int
    embeddedCount: int
    mode: str
    model: str


class CopilotIngestOut(BaseModel):
    embedded: int
    totalDocs: int
    mode: str
    detail: str


class CopilotChatRequest(BaseModel):
    question: str = Field(..., min_length=1)
    history: list[dict[str, str]] = []
    sessionId: str = "default-us-ops"


class CopilotChatOut(BaseModel):
    answer: str
    citations: list[str]
    suggestedAction: Optional[dict[str, Any]] = None
    mode: str
    fallbackReason: Optional[str] = None
    pinnedFocus: Optional[str] = None


class CopilotSessionOut(BaseModel):
    sessionId: str
    pinnedFocus: Optional[str] = None
    recentMessages: list[dict[str, Any]] = []


class SignupRequest(BaseModel):
    fullName: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field("Lead Supply Planner", min_length=2, max_length=80)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)


class UserOut(BaseModel):
    id: int
    fullName: str
    email: str
    role: str
    initials: str
    createdAt: str


class AuthResponseOut(BaseModel):
    token: str
    user: UserOut


class PurchaseOrderOut(BaseModel):
    id: int
    poNumber: str
    sku: str
    skuName: str
    warehouse: str
    unitCost: int
    supplier: str
    quantity: int
    totalEur: int
    status: str
    createdAt: str


class PoNotificationStatusOut(BaseModel):
    slackConfigured: bool


class PoActionOut(BaseModel):
    po: PurchaseOrderOut
    inventoryItem: Optional[InventoryOut] = None
    shipment: Optional[ShipmentOut] = None
    slackSent: bool = False
    detail: str


class RoadCorridorOut(BaseModel):
    key: str
    originId: str
    destId: str
    coords: list[list[float]]
    distanceKm: float
    durationHrs: float
    source: str


class TelemetryTickOut(BaseModel):
    hubs: list[HubOut]
    shipments: list[ShipmentOut]
    inventory: list[InventoryOut] = []
    purchaseOrders: list[PurchaseOrderOut] = []
    advancedIds: list[str]
    deliveredIds: list[str]


class DemoResetOut(BaseModel):
    hubs: list[HubOut]
    shipments: list[ShipmentOut]
    inventory: list[InventoryOut]
    exceptions: list[ExceptionOut]
    purchaseOrders: list[PurchaseOrderOut]




