import React, { useEffect, useState } from 'react';
import { CheckCircle2 } from 'lucide-react';
import {
  HUBS,
  INITIAL_EXCEPTIONS,
  INITIAL_INVENTORY,
  INITIAL_SHIPMENTS,
} from './data/controlTowerData';
import {
  api,
  getAuthToken,
  setAuthToken,
  setOnUnauthorized,
} from './api/client';
import AuthView from './components/AuthView';
import Sidebar from './components/Sidebar';
import TopBar from './components/TopBar';
import OverviewView from './components/OverviewView';
import ShipmentsView from './components/ShipmentsView';
import ShipmentDrawer from './components/ShipmentDrawer';
import RiskDetectionView from './components/RiskDetectionView';
import InventoryView from './components/InventoryView';
import ProcurementView from './components/ProcurementView';
import ExceptionsView from './components/ExceptionsView';
import CopilotDrawer from './components/CopilotDrawer';

const VIEW_META = {
  overview: {
    title: 'Supply Chain Control Tower',
    subtitle: 'Live US retail routes, delay risk alerts, and human-approved actions',
  },
  shipments: {
    title: 'Shipment Tracking',
    subtitle: 'Real-time US transit ledger comparing planned ETAs against AI predictions',
  },
  risk: {
    title: 'Predictive Risk Detection',
    subtitle: 'Explainable ML delay drivers and interactive What-If mitigation simulator',
  },
  inventory: {
    title: 'Inventory & Demand Forecasting',
    subtitle: 'US warehouse stock health and probabilistic demand forecasts',
  },
  procurement: {
    title: 'Procurement & Invoices',
    subtitle: 'Multi-line Purchase Orders, partial receiving, AP supplier bills, payments & PDFs',
  },
  exceptions: {
    title: 'Exception Management',
    subtitle: 'NLP-tagged disruptions, RAG corrective playbooks, and Slack escalations',
  },
};

export default function App() {
  const [darkMode, setDarkMode] = useState(() => {
    try {
      const saved = localStorage.getItem('meridian_theme');
      if (saved === 'dark') return true;
      if (saved === 'light') return false;
      return window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false;
    } catch {
      return false;
    }
  });

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode);
    try {
      localStorage.setItem('meridian_theme', darkMode ? 'dark' : 'light');
    } catch {
      // ignore storage errors
    }
  }, [darkMode]);

  const [activeTab, setActiveTab] = useState('overview');
  const [user, setUser] = useState(null);
  const [authChecking, setAuthChecking] = useState(true);
  const [backendOnline, setBackendOnline] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [hubs, setHubs] = useState(HUBS);
  const [shipments, setShipments] = useState(INITIAL_SHIPMENTS);
  const [inventory, setInventory] = useState(INITIAL_INVENTORY);
  const [purchaseOrders, setPurchaseOrders] = useState([]);
  const [invoices, setInvoices] = useState([]);
  const [exceptions, setExceptions] = useState(INITIAL_EXCEPTIONS);
  const [backendConnected, setBackendConnected] = useState(false);

  const [selectedShipmentId, setSelectedShipmentId] = useState(null);
  const [selectedRiskShipmentId, setSelectedRiskShipmentId] = useState(null);
  const [copilotOpen, setCopilotOpen] = useState(false);
  const [pendingPrompt, setPendingPrompt] = useState('');
  const [toast, setToast] = useState(null);

  const loadOperationalData = async () => {
    const [hubData, shipmentData, inventoryData, exceptionData, poData, invData] =
      await Promise.all([
        api.getHubs(),
        api.getShipments(),
        api.getInventory(),
        api.getExceptions(),
        api.getPurchaseOrders().catch(() => []),
        api.getInvoices().catch(() => []),
      ]);
    setHubs(hubData);
    setShipments(shipmentData);
    setInventory(inventoryData);
    setExceptions(exceptionData);
    setPurchaseOrders(Array.isArray(poData) ? poData : []);
    setInvoices(Array.isArray(invData) ? invData : []);
    setBackendConnected(true);
  };

  // Check backend health & restore session token on startup
  useEffect(() => {
    setOnUnauthorized(() => {
      setUser(null);
      setBackendConnected(false);
    });

    let cancelled = false;
    async function initAuth() {
      try {
        await api.health();
        if (cancelled) return;
        setBackendOnline(true);

        if (getAuthToken()) {
          try {
            const me = await api.me();
            if (!cancelled) {
              setUser(me);
              await loadOperationalData();
            }
          } catch {
            setAuthToken('');
          }
        }
      } catch {
        if (!cancelled) {
          setBackendOnline(false);
          setBackendConnected(false);
        }
      } finally {
        if (!cancelled) setAuthChecking(false);
      }
    }
    initAuth();
    return () => {
      cancelled = true;
      setOnUnauthorized(null);
    };
  }, []);

  const handleLogin = async (credentials) => {
    const res = await api.login(credentials);
    setAuthToken(res.token);
    setUser(res.user);
    await loadOperationalData();
    showToast(`Signed in as ${res.user.fullName}`);
  };

  const handleSignup = async (payload) => {
    const res = await api.signup(payload);
    setAuthToken(res.token);
    setUser(res.user);
    await loadOperationalData();
    showToast(`Welcome to Meridian Tower, ${res.user.fullName}`);
  };

  const handleOfflineDemo = (demoUser) => {
    setUser(demoUser);
    setBackendConnected(false);
    showToast('Entered offline demo mode');
  };

  const handleLogout = () => {
    setAuthToken('');
    setUser(null);
    setCopilotOpen(false);
    setSelectedShipmentId(null);
    setBackendConnected(false);
    setActiveTab('overview');
  };

  const handleResetDemo = async () => {
    if (!backendConnected) return;
    if (!window.confirm('Reset shipments, inventory, purchase orders, and exceptions back to the clean 12-shipment US retail dataset?')) {
      return;
    }
    try {
      const res = await api.resetDemo();
      setHubs(res.hubs);
      setShipments(res.shipments);
      setInventory(res.inventory);
      setExceptions(res.exceptions);
      setPurchaseOrders(res.purchaseOrders || []);
      const freshInvoices = await api.getInvoices().catch(() => []);
      setInvoices(Array.isArray(freshInvoices) ? freshInvoices : []);
      setSelectedShipmentId(null);
      showToast(`Demo dataset reset (${res.shipments.length} shipments, ${res.inventory.length} SKUs)`);
    } catch {
      showToast('Failed to reset demo dataset');
    }
  };

  const showToast = (message) => {
    setToast(message);
    setTimeout(() => {
      setToast((curr) => (curr === message ? null : curr));
    }, 3600);
  };

  const handleSearchChange = (value) => {
    setSearchQuery(value);
    const q = value.trim().toLowerCase();
    if (!q) return;
    if (q.includes('sku') || q.includes('stockout') || q.includes('inventory')) {
      setActiveTab('inventory');
    } else if (activeTab === 'overview' && q.length >= 3) {
      setActiveTab('shipments');
    }
  };

  const handleNlpParsed = (parsed) => {
    if (!parsed?.suggestedTab) return;
    if (activeTab === 'overview' || parsed.intent === 'InventoryLookup' || parsed.intent === 'ExceptionTriage') {
      setActiveTab(parsed.suggestedTab);
    }
  };

  const handleApproveMitigation = async (shipmentId, mitigation) => {
    setShipments((prev) =>
      prev.map((s) =>
        s.id === shipmentId
          ? {
              ...s,
              status: 'Mitigated',
              riskScore: mitigation.newRiskScore,
              predictedEta: mitigation.newPredictedEta,
              delayHours: 0,
              aiSummary: `Mitigation approved: ${mitigation.label}. Predicted ETA updated to ${mitigation.newPredictedEta}.`,
              mitigations: [],
            }
          : s
      )
    );
    if (backendConnected) {
      try {
        const updated = await api.mitigateShipment(shipmentId, mitigation.id);
        setShipments((prev) => prev.map((s) => (s.id === shipmentId ? updated : s)));
        const freshInv = await api.getInventory();
        setInventory(freshInv);
      } catch (err) {
        showToast(err.message || 'Failed to apply mitigation');
        return;
      }
    }
    showToast(`Mitigation approved for ${shipmentId} (${mitigation.etaDelta})`);
  };

  const handleRescoreAll = async (weatherMode = 'live') => {
    if (!backendConnected) return;
    try {
      const updated = await api.scoreAllRisk(weatherMode);
      setShipments(updated);
      showToast(
        weatherMode === 'stress'
          ? 'Re-scored with Winter Storm Stress-Test + XGBoost'
          : 'Synced live OpenWeather + XGBoost SHAP scores'
      );
    } catch {
      showToast('Failed to re-run ML scoring');
    }
  };

  const handleCreateInventory = async (payload) => {
    const created = await api.createInventory(payload);
    setInventory((prev) => [...prev, created]);
    showToast(`Added ${created.sku} (${created.name}) · ${created.status}`);
    return created;
  };

  const handleDraftPo = async (skuCode) => {
    const targetItem = inventory.find((i) => i.sku === skuCode);
    setInventory((prev) =>
      prev.map((item) =>
        item.sku === skuCode ? { ...item, poDrafted: true } : item
      )
    );
    if (backendConnected) {
      try {
        const [updated, pos] = await Promise.all([
          api.draftPo(skuCode),
          api.getPurchaseOrders(),
        ]);
        setInventory((prev) => prev.map((i) => (i.sku === skuCode ? updated : i)));
        setPurchaseOrders(Array.isArray(pos) ? pos : []);
      } catch {
        // keep optimistic state
      }
    } else if (targetItem && targetItem.recommendedReorder > 0) {
      const nextId = purchaseOrders.length + 1;
      setPurchaseOrders((prev) => [
        {
          id: nextId,
          poNumber: `PO-US-${String(nextId).padStart(4, '0')}`,
          sku: targetItem.sku,
          skuName: targetItem.name,
          warehouse: targetItem.warehouse,
          unitCost: targetItem.unitCost,
          supplier: targetItem.supplier,
          quantity: targetItem.recommendedReorder,
          totalEur: targetItem.recommendedReorder * targetItem.unitCost,
          status: 'Drafted',
          createdAt: 'Today (Demo)',
        },
        ...prev,
      ]);
    }
    showToast(`Purchase Order drafted for ${skuCode}`);
  };

  const handleSendPo = async (poId) => {
    if (backendConnected) {
      const res = await api.sendPurchaseOrder(poId);
      setPurchaseOrders((prev) =>
        prev.map((p) => (p.id === poId ? res.po : p))
      );
      if (res.shipment) {
        setShipments((prev) => [res.shipment, ...prev.filter((s) => s.id !== res.shipment.id)]);
      }
      if (res.inventoryItem) {
        setInventory((prev) =>
          prev.map((i) => (i.sku === res.inventoryItem.sku ? res.inventoryItem : i))
        );
      }
      showToast(res.detail || `${res.po.poNumber} marked Ordered`);
      return res;
    }
    setPurchaseOrders((prev) =>
      prev.map((p) => (p.id === poId ? { ...p, status: 'Ordered' } : p))
    );
    showToast('PO marked Ordered (offline demo mode)');
    return null;
  };

  const handleReceivePo = async (poId, lines = null) => {
    if (backendConnected) {
      const res = await api.receivePurchaseOrder(poId, lines);
      setPurchaseOrders((prev) =>
        prev.map((p) => (p.id === poId ? res.po : p))
      );
      // Reload inventory in case multi-line PO updated several SKUs
      const invRows = await api.getInventory().catch(() => null);
      if (Array.isArray(invRows)) setInventory(invRows);
      if (res.shipment) {
        setShipments((prev) =>
          prev.map((s) => (s.id === res.shipment.id ? res.shipment : s))
        );
      }
      showToast(res.detail || `${res.po.poNumber} received into warehouse stock`);
      return res;
    }
    const targetPo = purchaseOrders.find((p) => p.id === poId);
    setPurchaseOrders((prev) =>
      prev.map((p) => (p.id === poId ? { ...p, status: 'Received' } : p))
    );
    if (targetPo) {
      setInventory((prev) =>
        prev.map((i) => {
          if (i.sku !== targetPo.sku) return i;
          const nextStock = i.currentStock + targetPo.quantity;
          const nextDos = Number((nextStock / Math.max(1, i.dailyBurn)).toFixed(1));
          return {
            ...i,
            currentStock: nextStock,
            stockoutInDays: nextDos,
            status: nextStock >= i.safetyStock ? 'Healthy' : i.status,
            poDrafted: false,
          };
        })
      );
    }
    showToast('Stock received & replenished (offline demo mode)');
    return null;
  };

  const handleCreatePo = async (payload) => {
    const created = await api.createPurchaseOrder(payload);
    setPurchaseOrders((prev) => [created, ...prev]);
    showToast(`Created ${created.poNumber} ($${created.totalEur.toLocaleString()})`);
    return created;
  };

  const handleUpdatePo = async (poId, payload) => {
    const updated = await api.updatePurchaseOrder(poId, payload);
    setPurchaseOrders((prev) => prev.map((p) => (p.id === poId ? updated : p)));
    showToast(`Updated ${updated.poNumber}`);
    return updated;
  };

  const handleCancelPo = async (poId) => {
    const updated = await api.cancelPurchaseOrder(poId);
    setPurchaseOrders((prev) => prev.map((p) => (p.id === poId ? updated : p)));
    showToast(`Cancelled ${updated.poNumber}`);
    return updated;
  };

  const handleDownloadPoPdf = async (po) => {
    try {
      await api.downloadPurchaseOrderPdf(po.id, po.poNumber);
      showToast(`Downloaded ${po.poNumber}.pdf`);
    } catch (err) {
      showToast(err.message || 'Failed to generate PO PDF');
    }
  };

  const handleCreateInvoice = async (payload) => {
    const created = await api.createInvoice(payload);
    setInvoices((prev) => [created, ...prev]);
    if (created.poId) {
      api.getPurchaseOrders().then((pos) => Array.isArray(pos) && setPurchaseOrders(pos)).catch(() => {});
    }
    showToast(`Created ${created.invoiceNumber}`);
    return created;
  };

  const handleCreateInvoiceFromPo = async (poId) => {
    const created = await api.createInvoiceFromPo(poId);
    setInvoices((prev) => [created, ...prev]);
    api.getPurchaseOrders().then((pos) => Array.isArray(pos) && setPurchaseOrders(pos)).catch(() => {});
    showToast(`Generated ${created.invoiceNumber} from ${created.poNumber || 'PO'}`);
    return created;
  };

  const handleUpdateInvoice = async (invoiceId, payload) => {
    const updated = await api.updateInvoice(invoiceId, payload);
    setInvoices((prev) => prev.map((i) => (i.id === invoiceId ? updated : i)));
    showToast(`Updated ${updated.invoiceNumber}`);
    return updated;
  };

  const handleIssueInvoice = async (invoiceId) => {
    const updated = await api.issueInvoice(invoiceId);
    setInvoices((prev) => prev.map((i) => (i.id === invoiceId ? updated : i)));
    showToast(`${updated.invoiceNumber} issued`);
    return updated;
  };

  const handleRecordPayment = async (invoiceId, payload) => {
    const updated = await api.recordInvoicePayment(invoiceId, payload);
    setInvoices((prev) => prev.map((i) => (i.id === invoiceId ? updated : i)));
    showToast(`Payment recorded on ${updated.invoiceNumber} (${updated.status})`);
    return updated;
  };

  const handleVoidInvoice = async (invoiceId) => {
    const updated = await api.voidInvoice(invoiceId);
    setInvoices((prev) => prev.map((i) => (i.id === invoiceId ? updated : i)));
    showToast(`${updated.invoiceNumber} voided`);
    return updated;
  };

  const handleDownloadInvoicePdf = async (inv) => {
    try {
      await api.downloadInvoicePdf(inv.id, inv.invoiceNumber);
      showToast(`Downloaded ${inv.invoiceNumber}.pdf`);
    } catch (err) {
      showToast(err.message || 'Failed to generate invoice PDF');
    }
  };

  const handleForecastAll = async () => {
    if (!backendConnected) return;
    try {
      const updated = await api.forecastAllInventory();
      setInventory(updated);
      showToast('Updated demand curves & reorder targets via scikit-learn');
    } catch {
      showToast('Failed to re-run demand forecast');
    }
  };

  const handleSendChatAlert = async (exceptionId, messageText) => {
    const timestamp = new Date().toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
    });
    if (backendConnected) {
      try {
        const updated = await api.escalateException(exceptionId, messageText);
        setExceptions((prev) => prev.map((e) => (e.id === exceptionId ? updated : e)));
        if (updated.lastDeliveryMode === 'slack') {
          showToast(`Escalation card delivered live to Slack (${exceptionId})`);
        } else {
          showToast(
            updated.lastDeliveryDetail ||
              `Escalation logged in PostgreSQL (${exceptionId})`
          );
        }
        return updated;
      } catch {
        showToast('Escalation webhook failed — check backend logs');
        return null;
      }
    }
    setExceptions((prev) =>
      prev.map((e) =>
        e.id === exceptionId
          ? {
              ...e,
              escalated: true,
              escalatedAt: `Today, ${timestamp}`,
              defaultChatMessage: messageText,
              lastDeliveryMode: 'recorded',
            }
          : e
      )
    );
    showToast(`Escalation recorded in offline demo mode (${exceptionId})`);
    return null;
  };

  const handleResolveException = async (exceptionId) => {
    setExceptions((prev) =>
      prev.map((e) =>
        e.id === exceptionId
          ? { ...e, status: 'Resolved', slaTimer: 'Closed' }
          : e
      )
    );
    if (backendConnected) {
      try {
        const updated = await api.resolveException(exceptionId);
        setExceptions((prev) => prev.map((e) => (e.id === exceptionId ? updated : e)));
      } catch {
        // keep optimistic state
      }
    }
    showToast(`Exception ${exceptionId} marked as Resolved`);
  };

  const handleRetagNlp = async () => {
    if (!backendConnected) return;
    try {
      const updated = await api.retagExceptionsNlp();
      setExceptions(updated);
      showToast('Re-extracted exception entities with spaCy NER');
    } catch {
      showToast('Failed to re-tag exceptions');
    }
  };

  const handleCreateException = async (payload) => {
    if (!backendConnected) return null;
    try {
      const created = await api.createException(payload);
      setExceptions((prev) => [created, ...prev]);
      showToast(`Incident ${created.id} tagged by spaCy & saved`);
      return created;
    } catch {
      showToast('Failed to log incident');
      return null;
    }
  };

  const handleCreateShipment = async (payload) => {
    const created = await api.createShipment(payload);
    setShipments((prev) => [created, ...prev]);
    if (created.sku) {
      const freshInv = await api.getInventory();
      setInventory(freshInv);
    }
    showToast(
      `Shipment ${created.id} created & scored (${created.riskScore}/100 ML risk)`
    );
    return created;
  };

  const handleImportShipmentsCsv = async (csvText) => {
    const res = await api.importShipmentsCsv(csvText);
    if (res.shipments?.length) {
      setShipments((prev) => [...res.shipments, ...prev]);
      const freshInv = await api.getInventory();
      setInventory(freshInv);
    }
    showToast(
      `Imported ${res.imported} shipment${res.imported === 1 ? '' : 's'}${
        res.skipped ? ` (${res.skipped} skipped)` : ''
      }`
    );
    return res;
  };

  const handleAdvanceShipment = async (shipmentId) => {
    if (backendConnected) {
      try {
        const updated = await api.advanceShipment(shipmentId);
        setShipments((prev) => prev.map((s) => (s.id === shipmentId ? updated : s)));
        if (updated.status === 'Delivered' && updated.sku) {
          const [freshInv, freshPos] = await Promise.all([
            api.getInventory(),
            api.getPurchaseOrders(),
          ]);
          setInventory(freshInv);
          setPurchaseOrders(freshPos);
        }
        showToast(
          updated.status === 'Delivered'
            ? updated.inventoryApplied
              ? `${shipmentId} delivered · +${updated.quantity} units added to ${updated.sku}`
              : `${shipmentId} marked Delivered`
            : `${shipmentId} advanced to next transit checkpoint`
        );
        return updated;
      } catch (err) {
        showToast(`Failed to advance ${shipmentId}: ${err.message || 'Server error'}`);
        return null;
      }
    }
    setShipments((prev) =>
      prev.map((s) => {
        if (s.id !== shipmentId || s.status === 'Delivered') return s;
        const ms = (s.milestones || []).map((m) => ({ ...m }));
        const actIdx = ms.findIndex((m) => m.state === 'active');
        if (actIdx >= 0) {
          ms[actIdx].state = 'done';
          const nxt = ms.findIndex((m, idx) => idx > actIdx && m.state === 'upcoming');
          if (nxt >= 0) {
            ms[nxt].state = 'active';
            return { ...s, milestones: ms };
          }
        }
        return { ...s, status: 'Delivered', delayHours: 0, riskScore: 6, milestones: ms.map((m) => ({ ...m, state: 'done' })) };
      })
    );
    showToast(`${shipmentId} checkpoint updated`);
    return null;
  };

  const handleDeliverShipment = async (shipmentId) => {
    if (backendConnected) {
      try {
        const updated = await api.deliverShipment(shipmentId);
        setShipments((prev) => prev.map((s) => (s.id === shipmentId ? updated : s)));
        if (updated.sku) {
          const [freshInv, freshPos] = await Promise.all([
            api.getInventory(),
            api.getPurchaseOrders(),
          ]);
          setInventory(freshInv);
          setPurchaseOrders(freshPos);
        }
        showToast(
          updated.inventoryApplied && updated.sku
            ? `${shipmentId} delivered · +${updated.quantity} units added to ${updated.sku}`
            : `${shipmentId} marked Delivered (receipt signed)`
        );
        return updated;
      } catch (err) {
        showToast(`Failed to mark ${shipmentId} delivered: ${err.message || 'Server error'}`);
        return null;
      }
    }
    setShipments((prev) =>
      prev.map((s) =>
        s.id === shipmentId
          ? {
              ...s,
              status: 'Delivered',
              delayHours: 0,
              riskScore: 6,
              mitigations: [],
              milestones: (s.milestones || []).map((m) => ({ ...m, state: 'done' })),
            }
          : s
      )
    );
    showToast(`${shipmentId} marked Delivered`);
    return null;
  };

  const handleTelemetryTick = async () => {
    if (backendConnected) {
      try {
        const res = await api.tickTelemetry();
        setHubs(res.hubs);
        setShipments(res.shipments);
        if (res.inventory?.length) setInventory(res.inventory);
        if (res.purchaseOrders?.length) setPurchaseOrders(res.purchaseOrders);
        if (res.deliveredIds?.length) {
          showToast(`Telemetry update: ${res.deliveredIds.join(', ')} Delivered (inventory updated)`);
        }
      } catch {
        // ignore transient tick errors
      }
      return;
    }
    const target = shipments.find((s) => s.status !== 'Delivered');
    if (target) await handleAdvanceShipment(target.id);
  };

  const handleAskCopilot = (promptText) => {
    setPendingPrompt(promptText);
    setCopilotOpen(true);
  };

  const handleCopilotNavigate = (action) => {
    if (action.shipmentId) {
      setSelectedRiskShipmentId(action.shipmentId);
    }
    if (action.tab) {
      setActiveTab(action.tab);
    }
  };

  const selectedShipment =
    shipments.find((s) => s.id === selectedShipmentId) || null;

  const atRiskCount = shipments.filter(
    (s) => s.status === 'At Risk' || s.status === 'Delayed'
  ).length;
  const openExceptionCount = exceptions.filter((e) => e.status === 'Open').length;
  const stockoutCount = inventory.filter(
    (i) => i.status === 'Stockout Risk' && !i.poDrafted
  ).length;
  const overdueInvoiceCount = invoices.filter((i) => i.isOverdue).length;

  if (authChecking) {
    return (
      <div className="flex h-screen items-center justify-center bg-slate-50 text-xs text-slate-500 dark:bg-slate-950 dark:text-slate-400">
        Verifying Meridian Tower session…
      </div>
    );
  }

  if (!user) {
    return (
      <AuthView
        darkMode={darkMode}
        onToggleDarkMode={() => setDarkMode((d) => !d)}
        backendOnline={backendOnline}
        onLogin={handleLogin}
        onSignup={handleSignup}
        onOfflineDemo={handleOfflineDemo}
      />
    );
  }

  const meta = VIEW_META[activeTab];

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50 text-slate-900 transition-colors dark:bg-slate-950 dark:text-slate-100">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        atRiskCount={atRiskCount}
        openExceptionCount={openExceptionCount}
        stockoutCount={stockoutCount}
        overdueInvoiceCount={overdueInvoiceCount}
        backendConnected={backendConnected}
        user={user}
        onLogout={handleLogout}
        onResetDemo={handleResetDemo}
      />

      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <TopBar
          title={meta.title}
          subtitle={meta.subtitle}
          searchQuery={searchQuery}
          onSearchChange={handleSearchChange}
          onNlpParsed={handleNlpParsed}
          backendConnected={backendConnected}
          copilotOpen={copilotOpen}
          onOpenCopilot={() => setCopilotOpen((o) => !o)}
          darkMode={darkMode}
          onToggleDarkMode={() => setDarkMode((d) => !d)}
        />

        <main className="flex-1 overflow-y-auto p-6">
          <div className="mx-auto max-w-7xl">
            {activeTab === 'overview' && (
              <OverviewView
                hubs={hubs}
                shipments={shipments}
                inventory={inventory}
                exceptions={exceptions}
                darkMode={darkMode}
                backendConnected={backendConnected}
                onSelectShipment={(s) => setSelectedShipmentId(s.id)}
                onNavigate={setActiveTab}
                onAskCopilot={handleAskCopilot}
                onTelemetryTick={handleTelemetryTick}
              />
            )}

            {activeTab === 'shipments' && (
              <ShipmentsView
                shipments={shipments}
                hubs={hubs}
                inventory={inventory}
                backendConnected={backendConnected}
                searchQuery={searchQuery}
                onSelectShipment={(s) => setSelectedShipmentId(s.id)}
                onCreateShipment={handleCreateShipment}
                onImportShipmentsCsv={handleImportShipmentsCsv}
              />
            )}

            {activeTab === 'risk' && (
              <RiskDetectionView
                shipments={shipments}
                selectedRiskShipmentId={selectedRiskShipmentId}
                backendConnected={backendConnected}
                onApproveMitigation={handleApproveMitigation}
                onRescoreAll={handleRescoreAll}
              />
            )}

            {activeTab === 'inventory' && (
              <InventoryView
                inventory={inventory}
                hubs={hubs}
                searchQuery={searchQuery}
                darkMode={darkMode}
                backendConnected={backendConnected}
                onCreateInventory={handleCreateInventory}
                onForecastAll={handleForecastAll}
                onOpenProcurement={() => setActiveTab('procurement')}
              />
            )}

            {activeTab === 'procurement' && (
              <ProcurementView
                purchaseOrders={purchaseOrders}
                invoices={invoices}
                inventory={inventory}
                shipments={shipments}
                hubs={hubs}
                searchQuery={searchQuery}
                backendConnected={backendConnected}
                onCreatePo={handleCreatePo}
                onUpdatePo={handleUpdatePo}
                onCancelPo={handleCancelPo}
                onSendPo={handleSendPo}
                onReceivePo={handleReceivePo}
                onDownloadPoPdf={handleDownloadPoPdf}
                onCreateInvoice={handleCreateInvoice}
                onCreateInvoiceFromPo={handleCreateInvoiceFromPo}
                onUpdateInvoice={handleUpdateInvoice}
                onIssueInvoice={handleIssueInvoice}
                onRecordPayment={handleRecordPayment}
                onVoidInvoice={handleVoidInvoice}
                onDownloadInvoicePdf={handleDownloadInvoicePdf}
              />
            )}

            {activeTab === 'exceptions' && (
              <ExceptionsView
                exceptions={exceptions}
                backendConnected={backendConnected}
                onSendChatAlert={handleSendChatAlert}
                onResolveException={handleResolveException}
                onRetagNlp={handleRetagNlp}
                onCreateException={handleCreateException}
              />
            )}
          </div>
        </main>
      </div>

      {/* Right Slide-Over AI Copilot */}
      <CopilotDrawer
        open={copilotOpen}
        onClose={() => setCopilotOpen(false)}
        backendConnected={backendConnected}
        user={user}
        pendingPrompt={pendingPrompt}
        onClearPendingPrompt={() => setPendingPrompt('')}
        onActionNavigate={handleCopilotNavigate}
      />

      {/* Slide-Over Shipment Detail Drawer */}
      <ShipmentDrawer
        shipment={selectedShipment}
        onClose={() => setSelectedShipmentId(null)}
        onAdvanceShipment={handleAdvanceShipment}
        onDeliverShipment={handleDeliverShipment}
        onInspectRisk={(shp) => {
          setSelectedShipmentId(null);
          setSelectedRiskShipmentId(shp.id);
          setActiveTab('risk');
        }}
        onAskCopilot={(promptText) => {
          setSelectedShipmentId(null);
          handleAskCopilot(promptText);
        }}
      />

      {/* Modest Confirmation Toast */}
      {toast && (
        <div className="fixed bottom-5 right-5 z-[1200] flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-900 px-4 py-2.5 text-xs font-medium text-white shadow-lg dark:border-slate-700 dark:bg-slate-800">
          <CheckCircle2 className="h-4 w-4 text-emerald-400" />
          <span>{toast}</span>
        </div>
      )}
    </div>
  );
}
