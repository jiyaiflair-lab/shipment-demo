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


class PurchaseOrderItemIn(BaseModel):
    sku: str = Field(..., min_length=1, max_length=30)
    description: Optional[str] = Field(None, max_length=180)
    orderedQty: int = Field(..., ge=1, le=1000000)
    unitPrice: float = Field(..., ge=0.01, le=10000000)


class PurchaseOrderItemOut(BaseModel):
    id: int
    sku: str
    description: str
    orderedQty: int
    receivedQty: int
    unitPrice: float
    lineTotal: float


class PurchaseOrderCreateRequest(BaseModel):
    supplier: str = Field(..., min_length=2, max_length=120)
    warehouse: str = Field(..., min_length=2, max_length=80)
    expectedDelivery: Optional[str] = Field(None, max_length=40)
    paymentTerms: str = Field("Net 30", min_length=2, max_length=40)
    taxAmount: float = Field(0.0, ge=0.0)
    shippingCost: float = Field(0.0, ge=0.0)
    notes: Optional[str] = None
    items: list[PurchaseOrderItemIn] = Field(..., min_length=1)


class PurchaseOrderUpdateRequest(BaseModel):
    supplier: Optional[str] = Field(None, min_length=2, max_length=120)
    warehouse: Optional[str] = Field(None, min_length=2, max_length=80)
    expectedDelivery: Optional[str] = Field(None, max_length=40)
    paymentTerms: Optional[str] = Field(None, min_length=2, max_length=40)
    taxAmount: Optional[float] = Field(None, ge=0.0)
    shippingCost: Optional[float] = Field(None, ge=0.0)
    notes: Optional[str] = None
    items: Optional[list[PurchaseOrderItemIn]] = None


class PoReceiveLineIn(BaseModel):
    itemId: Optional[int] = None
    sku: Optional[str] = None
    receivedQty: int = Field(..., ge=0, le=1000000)


class PoReceiveRequest(BaseModel):
    lines: Optional[list[PoReceiveLineIn]] = None


class PurchaseOrderOut(BaseModel):
    id: int
    poNumber: str
    sku: str
    skuName: str
    warehouse: str
    unitCost: int
    supplier: str
    quantity: int
    receivedQty: int = 0
    subtotal: float = 0.0
    taxAmount: float = 0.0
    shippingCost: float = 0.0
    totalEur: int
    expectedDelivery: Optional[str] = None
    paymentTerms: str = "Net 30"
    notes: Optional[str] = None
    createdBy: Optional[str] = None
    status: str
    createdAt: str
    items: list[PurchaseOrderItemOut] = []
    linkedShipmentIds: list[str] = []
    linkedInvoiceCount: int = 0


class PoNotificationStatusOut(BaseModel):
    slackConfigured: bool


class PoActionOut(BaseModel):
    po: PurchaseOrderOut
    inventoryItem: Optional[InventoryOut] = None
    shipment: Optional[ShipmentOut] = None
    slackSent: bool = False
    detail: str


class InvoiceItemIn(BaseModel):
    sku: Optional[str] = Field(None, max_length=30)
    description: str = Field(..., min_length=1, max_length=180)
    quantity: int = Field(..., ge=1, le=1000000)
    unitPrice: float = Field(..., ge=0.0, le=10000000)


class InvoiceItemOut(BaseModel):
    id: int
    sku: Optional[str] = None
    description: str
    quantity: int
    unitPrice: float
    lineTotal: float


class InvoicePaymentIn(BaseModel):
    amount: float = Field(..., gt=0.0)
    method: str = Field("ACH", min_length=2, max_length=40)
    reference: Optional[str] = Field(None, max_length=80)
    paidAt: Optional[str] = Field(None, max_length=30)


class InvoicePaymentOut(BaseModel):
    id: int
    amount: float
    method: str
    reference: Optional[str] = None
    paidAt: str
    recordedBy: Optional[str] = None


class InvoiceCreateRequest(BaseModel):
    vendor: str = Field(..., min_length=2, max_length=120)
    vendorInvoiceRef: Optional[str] = Field(None, max_length=60)
    poId: Optional[int] = None
    shipmentId: Optional[str] = Field(None, max_length=20)
    warehouse: str = Field("Chicago Midwest Hub", min_length=2, max_length=80)
    issueDate: Optional[str] = Field(None, max_length=20)
    dueDate: Optional[str] = Field(None, max_length=20)
    paymentTerms: str = Field("Net 30", min_length=2, max_length=40)
    taxRate: float = Field(0.0, ge=0.0, le=100.0)
    freightCost: float = Field(0.0, ge=0.0)
    discount: float = Field(0.0, ge=0.0)
    notes: Optional[str] = None
    items: list[InvoiceItemIn] = Field(..., min_length=1)


class InvoiceUpdateRequest(BaseModel):
    vendor: Optional[str] = Field(None, min_length=2, max_length=120)
    vendorInvoiceRef: Optional[str] = Field(None, max_length=60)
    warehouse: Optional[str] = Field(None, min_length=2, max_length=80)
    issueDate: Optional[str] = Field(None, max_length=20)
    dueDate: Optional[str] = Field(None, max_length=20)
    paymentTerms: Optional[str] = Field(None, min_length=2, max_length=40)
    taxRate: Optional[float] = Field(None, ge=0.0, le=100.0)
    freightCost: Optional[float] = Field(None, ge=0.0)
    discount: Optional[float] = Field(None, ge=0.0)
    notes: Optional[str] = None
    items: Optional[list[InvoiceItemIn]] = None


class InvoiceOut(BaseModel):
    id: int
    invoiceNumber: str
    vendorInvoiceRef: Optional[str] = None
    poId: Optional[int] = None
    poNumber: Optional[str] = None
    shipmentId: Optional[str] = None
    vendor: str
    warehouse: str
    currency: str = "USD"
    issueDate: str
    dueDate: str
    paymentTerms: str
    subtotal: float
    taxRate: float
    taxAmount: float
    freightCost: float
    discount: float
    totalAmount: float
    amountPaid: float
    balanceDue: float
    status: str
    isOverdue: bool = False
    notes: Optional[str] = None
    createdBy: Optional[str] = None
    createdAt: str
    items: list[InvoiceItemOut] = []
    payments: list[InvoicePaymentOut] = []


class ProcurementSummaryOut(BaseModel):
    openPoCount: int
    openPoValue: float
    pendingReceiptCount: int
    totalInvoiceCount: int
    totalInvoicedValue: float
    unpaidInvoiceCount: int
    outstandingBalance: float
    overdueInvoiceCount: int
    overdueBalance: float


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




