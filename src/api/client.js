const API_BASE =
  import.meta.env.VITE_API_URL ||
  `http://${window.location.hostname || 'localhost'}:8001`;

const TOKEN_KEY = 'meridian_token';
let onUnauthorizedCallback = null;

export function getAuthToken() {
  try {
    return localStorage.getItem(TOKEN_KEY) || '';
  } catch {
    return '';
  }
}

export function setAuthToken(token) {
  try {
    if (token) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

export function setOnUnauthorized(cb) {
  onUnauthorizedCallback = cb;
}

async function request(path, options = {}) {
  const token = getAuthToken();
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {}),
    },
    ...options,
  });
  if (!res.ok) {
    if (res.status === 401 && !path.startsWith('/api/auth/login') && !path.startsWith('/api/auth/signup')) {
      setAuthToken('');
      if (onUnauthorizedCallback) onUnauthorizedCallback();
    }
    let detail = res.statusText;
    try {
      const errBody = await res.json();
      if (Array.isArray(errBody?.detail)) {
        detail = errBody.detail.map((d) => d?.msg || String(d)).join('. ');
      } else if (errBody?.detail) {
        detail = errBody.detail;
      }
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail || `API ${res.status}`);
  }
  return res.json();
}

async function downloadFile(path, filename) {
  const token = getAuthToken();
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const errBody = await res.json();
      if (errBody?.detail) detail = errBody.detail;
    } catch {
      // ignore
    }
    throw new Error(detail || `API ${res.status}`);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export const api = {
  health: () => request('/api/health'),
  signup: (payload) =>
    request('/api/auth/signup', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  login: (payload) =>
    request('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  me: () => request('/api/auth/me'),
  getHubs: () => request('/api/hubs'),
  getShipments: () => request('/api/shipments'),
  createShipment: (payload) =>
    request('/api/shipments', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  importShipmentsCsv: (csvText) =>
    request('/api/shipments/import-csv', {
      method: 'POST',
      body: JSON.stringify({ csvText }),
    }),
  mitigateShipment: (shipmentId, mitigationId) =>
    request(`/api/shipments/${encodeURIComponent(shipmentId)}/mitigate`, {
      method: 'POST',
      body: JSON.stringify({ mitigationId }),
    }),
  advanceShipment: (shipmentId) =>
    request(`/api/shipments/${encodeURIComponent(shipmentId)}/advance`, {
      method: 'POST',
    }),
  deliverShipment: (shipmentId) =>
    request(`/api/shipments/${encodeURIComponent(shipmentId)}/deliver`, {
      method: 'POST',
    }),
  getEuropeRoutes: () => request('/api/routes/europe'),
  tickTelemetry: () => request('/api/telemetry/tick', { method: 'POST' }),
  resetDemo: () => request('/api/demo/reset', { method: 'POST' }),
  getInventory: () => request('/api/inventory'),
  createInventory: (payload) =>
    request('/api/inventory', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getForecastModelInfo: () => request('/api/inventory/model-info'),
  forecastAllInventory: () =>
    request('/api/inventory/forecast-all', { method: 'POST' }),
  simulateInventory: (sku, demandMultiplier) =>
    request(`/api/inventory/${encodeURIComponent(sku)}/simulate`, {
      method: 'POST',
      body: JSON.stringify({ demandMultiplier }),
    }),
  draftPo: (sku) =>
    request(`/api/inventory/${encodeURIComponent(sku)}/draft-po`, {
      method: 'POST',
    }),
  getPurchaseOrders: () => request('/api/purchase-orders'),
  createPurchaseOrder: (payload) =>
    request('/api/purchase-orders', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updatePurchaseOrder: (poId, payload) =>
    request(`/api/purchase-orders/${poId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  cancelPurchaseOrder: (poId) =>
    request(`/api/purchase-orders/${poId}/cancel`, {
      method: 'POST',
    }),
  downloadPurchaseOrderPdf: (poId, poNumber) =>
    downloadFile(`/api/purchase-orders/${poId}/pdf`, `${poNumber || `PO-${poId}`}.pdf`),
  getPoNotificationStatus: () => request('/api/purchase-orders/notification-status'),
  sendPurchaseOrder: (poId) =>
    request(`/api/purchase-orders/${poId}/send`, {
      method: 'POST',
    }),
  receivePurchaseOrder: (poId, lines = null) =>
    request(`/api/purchase-orders/${poId}/receive`, {
      method: 'POST',
      body: JSON.stringify(lines ? { lines } : {}),
    }),
  getProcurementSummary: () => request('/api/procurement/summary'),
  getInvoices: (status = 'all') =>
    request(`/api/invoices${status && status !== 'all' ? `?status=${encodeURIComponent(status)}` : ''}`),
  createInvoice: (payload) =>
    request('/api/invoices', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  createInvoiceFromPo: (poId) =>
    request(`/api/invoices/from-po/${poId}`, {
      method: 'POST',
    }),
  createInvoiceFromShipment: (shipmentId) =>
    request(`/api/invoices/from-shipment/${encodeURIComponent(shipmentId)}`, {
      method: 'POST',
    }),
  updateInvoice: (invoiceId, payload) =>
    request(`/api/invoices/${invoiceId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  issueInvoice: (invoiceId) =>
    request(`/api/invoices/${invoiceId}/issue`, {
      method: 'POST',
    }),
  recordInvoicePayment: (invoiceId, payload) =>
    request(`/api/invoices/${invoiceId}/payments`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  voidInvoice: (invoiceId) =>
    request(`/api/invoices/${invoiceId}/void`, {
      method: 'POST',
    }),
  downloadInvoicePdf: (invoiceId, invoiceNumber) =>
    downloadFile(`/api/invoices/${invoiceId}/pdf`, `${invoiceNumber || `INV-${invoiceId}`}.pdf`),
  getExceptions: () => request('/api/exceptions'),
  createException: (payload) =>
    request('/api/exceptions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  retagExceptionsNlp: () =>
    request('/api/exceptions/retag-all', { method: 'POST' }),
  resolveException: (exceptionId) =>
    request(`/api/exceptions/${encodeURIComponent(exceptionId)}/resolve`, {
      method: 'POST',
    }),
  escalateException: (exceptionId, message) =>
    request(`/api/exceptions/${encodeURIComponent(exceptionId)}/escalate`, {
      method: 'POST',
      body: JSON.stringify({ message }),
    }),
  getEscalationStatus: () => request('/api/escalations/status'),
  getExceptionLogs: (exceptionId) =>
    request(`/api/exceptions/${encodeURIComponent(exceptionId)}/logs`),
  getKnowledge: () => request('/api/knowledge'),
  getCopilotStatus: () => request('/api/copilot/status'),
  getCopilotSession: (sessionId = 'default-us-ops') =>
    request(`/api/copilot/session/${encodeURIComponent(sessionId)}`),
  clearCopilotSession: (sessionId = 'default-us-ops') =>
    request(`/api/copilot/session/${encodeURIComponent(sessionId)}`, {
      method: 'DELETE',
    }),
  ingestCopilotKnowledge: () =>
    request('/api/copilot/ingest', { method: 'POST' }),
  askCopilot: (question, history = [], sessionId = 'default-us-ops') =>
    request('/api/copilot/chat', {
      method: 'POST',
      body: JSON.stringify({ question, history, sessionId }),
    }),
  getNlpModelInfo: () => request('/api/nlp/model-info'),
  parseNlpQuery: (query) =>
    request('/api/nlp/parse-query', {
      method: 'POST',
      body: JSON.stringify({ query }),
    }),
  getRiskModelInfo: () => request('/api/risk/model-info'),
  getEuropeWeather: () => request('/api/weather/europe'),
  scoreAllRisk: (weatherMode = 'live') =>
    request(`/api/risk/score-all?weatherMode=${encodeURIComponent(weatherMode)}`, {
      method: 'POST',
    }),
  simulateRisk: (shipmentId, mitigationId) =>
    request('/api/risk/simulate', {
      method: 'POST',
      body: JSON.stringify({ shipmentId, mitigationId }),
    }),
};
