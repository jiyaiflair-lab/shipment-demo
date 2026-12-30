import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Ban,
  CreditCard,
  Download,
  Edit3,
  FilePlus2,
  FileText,
  MessageSquare,
  PackageCheck,
  Plus,
  Receipt,
  Send,
  Wallet,
} from 'lucide-react';
import { api } from '../api/client';
import InvoiceDetailDrawer from './InvoiceDetailDrawer';
import {
  CreateInvoiceModal,
  CreatePoModal,
  ReceivePoModal,
  RecordPaymentModal,
} from './ProcurementModals';

const PO_FILTERS = ['All', 'Drafted', 'Ordered', 'Partially Received', 'Received', 'Cancelled'];
const INV_FILTERS = ['All', 'Draft', 'Issued', 'Partially Paid', 'Paid', 'Overdue', 'Void'];

const PO_BADGE = {
  Drafted:
    'bg-amber-50 text-amber-700 ring-1 ring-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:ring-amber-800',
  Ordered:
    'bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200 dark:bg-indigo-950/50 dark:text-indigo-300 dark:ring-indigo-800',
  'Partially Received':
    'bg-sky-50 text-sky-700 ring-1 ring-sky-200 dark:bg-sky-950/50 dark:text-sky-300 dark:ring-sky-800',
  Received:
    'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:ring-emerald-800',
  Cancelled:
    'bg-slate-100 text-slate-600 ring-1 ring-slate-200 dark:bg-slate-800 dark:text-slate-400 dark:ring-slate-700',
};

const INV_BADGE = {
  Draft:
    'bg-amber-50 text-amber-700 ring-1 ring-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:ring-amber-800',
  Issued:
    'bg-indigo-50 text-indigo-700 ring-1 ring-indigo-200 dark:bg-indigo-950/50 dark:text-indigo-300 dark:ring-indigo-800',
  'Partially Paid':
    'bg-sky-50 text-sky-700 ring-1 ring-sky-200 dark:bg-sky-950/50 dark:text-sky-300 dark:ring-sky-800',
  Paid:
    'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:ring-emerald-800',
  Overdue:
    'bg-rose-50 text-rose-700 ring-1 ring-rose-200 dark:bg-rose-950/50 dark:text-rose-300 dark:ring-rose-800',
  Void:
    'bg-slate-100 text-slate-600 ring-1 ring-slate-200 dark:bg-slate-800 dark:text-slate-400 dark:ring-slate-700',
};

function money(val, dec = 0) {
  return `$${Number(val || 0).toLocaleString(undefined, {
    minimumFractionDigits: dec,
    maximumFractionDigits: dec,
  })}`;
}

export default function ProcurementView({
  purchaseOrders = [],
  invoices = [],
  inventory = [],
  shipments = [],
  hubs = [],
  searchQuery = '',
  backendConnected = false,
  onCreatePo,
  onUpdatePo,
  onCancelPo,
  onSendPo,
  onReceivePo,
  onDownloadPoPdf,
  onCreateInvoice,
  onCreateInvoiceFromPo,
  onUpdateInvoice,
  onIssueInvoice,
  onRecordPayment,
  onVoidInvoice,
  onDownloadInvoicePdf,
}) {
  const [subTab, setSubTab] = useState('pos');
  const [poFilter, setPoFilter] = useState('All');
  const [invFilter, setInvFilter] = useState('All');
  const [notifStatus, setNotifStatus] = useState(null);

  const [poModalOpen, setPoModalOpen] = useState(false);
  const [editingPo, setEditingPo] = useState(null);
  const [receivingPo, setReceivingPo] = useState(null);

  const [invModalOpen, setInvModalOpen] = useState(false);
  const [editingInv, setEditingInv] = useState(null);
  const [selectedInvId, setSelectedInvId] = useState(null);
  const [payingInv, setPayingInv] = useState(null);
  const [busyKey, setBusyKey] = useState('');

  useEffect(() => {
    if (!backendConnected) return;
    api
      .getPoNotificationStatus()
      .then((res) => setNotifStatus(res))
      .catch(() => {});
  }, [backendConnected]);

  const summary = useMemo(() => {
    const openPos = purchaseOrders.filter((p) =>
      ['Drafted', 'Ordered', 'Partially Received'].includes(p.status)
    );
    const pendingReceipts = purchaseOrders.filter((p) =>
      ['Ordered', 'Partially Received'].includes(p.status)
    );
    const unpaidInvs = invoices.filter(
      (i) => i.status !== 'Void' && i.status !== 'Paid' && (i.balanceDue || 0) > 0.01
    );
    const overdueInvs = unpaidInvs.filter((i) => i.isOverdue);
    return {
      openPoCount: openPos.length,
      openPoValue: openPos.reduce((a, b) => a + Number(b.totalEur || 0), 0),
      pendingReceiptCount: pendingReceipts.length,
      unpaidInvoiceCount: unpaidInvs.length,
      outstandingBalance: unpaidInvs.reduce((a, b) => a + Number(b.balanceDue || 0), 0),
      overdueInvoiceCount: overdueInvs.length,
      overdueBalance: overdueInvs.reduce((a, b) => a + Number(b.balanceDue || 0), 0),
    };
  }, [purchaseOrders, invoices]);

  const filteredPos = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return purchaseOrders.filter((po) => {
      if (poFilter !== 'All' && po.status !== poFilter) return false;
      if (!q) return true;
      return `${po.poNumber} ${po.supplier} ${po.warehouse} ${po.sku} ${po.skuName}`
        .toLowerCase()
        .includes(q);
    });
  }, [purchaseOrders, poFilter, searchQuery]);

  const filteredInvs = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return invoices.filter((inv) => {
      if (invFilter === 'Overdue' && !inv.isOverdue) return false;
      if (invFilter !== 'All' && invFilter !== 'Overdue' && inv.status !== invFilter) return false;
      if (!q) return true;
      return `${inv.invoiceNumber} ${inv.vendorInvoiceRef || ''} ${inv.vendor} ${inv.poNumber || ''} ${inv.shipmentId || ''}`
        .toLowerCase()
        .includes(q);
    });
  }, [invoices, invFilter, searchQuery]);

  const selectedInvoice =
    invoices.find((i) => i.id === selectedInvId) || null;

  const runBusy = async (key, fn) => {
    setBusyKey(key);
    try {
      await fn();
    } finally {
      setBusyKey('');
    }
  };

  return (
    <div className="space-y-6">
      {/* KPI Strip */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-card dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
            <span>Open PO Value</span>
            <FileText className="h-4 w-4 text-indigo-500" />
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-slate-900 dark:text-slate-100">
            {money(summary.openPoValue)}
          </div>
          <div className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
            {summary.openPoCount} active order{summary.openPoCount === 1 ? '' : 's'}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-card dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
            <span>Pending Receipts</span>
            <PackageCheck className="h-4 w-4 text-sky-500" />
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-slate-900 dark:text-slate-100">
            {summary.pendingReceiptCount}
          </div>
          <div className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
            Ordered or partially received
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-card dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
            <span>Outstanding AP Balance</span>
            <Wallet className="h-4 w-4 text-amber-500" />
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-slate-900 dark:text-slate-100">
            {money(summary.outstandingBalance, 2)}
          </div>
          <div className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
            {summary.unpaidInvoiceCount} unpaid bill{summary.unpaidInvoiceCount === 1 ? '' : 's'}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-card dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
            <span>Overdue AP Bills</span>
            <AlertTriangle className="h-4 w-4 text-rose-500" />
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-rose-600 dark:text-rose-400">
            {money(summary.overdueBalance, 2)}
          </div>
          <div className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
            {summary.overdueInvoiceCount} past due date
          </div>
        </div>
      </div>

      {/* Main Card with Sub-Tabs */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-card dark:border-slate-800 dark:bg-slate-900">
        {/* Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-3.5 dark:border-slate-800">
          <div className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-0.5 dark:border-slate-700 dark:bg-slate-800">
            <button
              onClick={() => setSubTab('pos')}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition ${
                subTab === 'pos'
                  ? 'bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-white'
                  : 'text-slate-600 hover:text-slate-900 dark:text-slate-300'
              }`}
            >
              <FileText className="h-3.5 w-3.5" />
              Purchase Orders
              <span className="rounded-full bg-slate-200/80 px-1.5 font-mono text-[10px] dark:bg-slate-700">
                {purchaseOrders.length}
              </span>
            </button>
            <button
              onClick={() => setSubTab('invoices')}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition ${
                subTab === 'invoices'
                  ? 'bg-white text-slate-900 shadow-sm dark:bg-slate-900 dark:text-white'
                  : 'text-slate-600 hover:text-slate-900 dark:text-slate-300'
              }`}
            >
              <Receipt className="h-3.5 w-3.5" />
              AP Invoices
              <span className="rounded-full bg-slate-200/80 px-1.5 font-mono text-[10px] dark:bg-slate-700">
                {invoices.length}
              </span>
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium ${
                notifStatus?.slackConfigured
                  ? 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:ring-emerald-800'
                  : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400'
              }`}
            >
              <MessageSquare className="h-3 w-3" />
              {notifStatus?.slackConfigured ? 'Slack PO Live' : 'ReportLab PDF Live'}
            </span>

            {subTab === 'pos' ? (
              <button
                onClick={() => {
                  setEditingPo(null);
                  setPoModalOpen(true);
                }}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white transition hover:bg-indigo-700"
              >
                <Plus className="h-3.5 w-3.5" />
                Create PO
              </button>
            ) : (
              <button
                onClick={() => {
                  setEditingInv(null);
                  setInvModalOpen(true);
                }}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white transition hover:bg-indigo-700"
              >
                <Plus className="h-3.5 w-3.5" />
                Create Invoice
              </button>
            )}
          </div>
        </div>

        {/* Status filter pills */}
        <div className="flex flex-wrap items-center gap-1.5 border-b border-slate-100 px-5 py-2.5 dark:border-slate-800">
          {(subTab === 'pos' ? PO_FILTERS : INV_FILTERS).map((st) => {
            const active = (subTab === 'pos' ? poFilter : invFilter) === st;
            return (
              <button
                key={st}
                onClick={() => (subTab === 'pos' ? setPoFilter(st) : setInvFilter(st))}
                className={`rounded-md px-2.5 py-1 text-[11px] font-medium transition ${
                  active
                    ? 'bg-slate-900 text-white dark:bg-indigo-600'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700'
                }`}
              >
                {st}
              </button>
            );
          })}
        </div>

        {/* PURCHASE ORDERS TABLE */}
        {subTab === 'pos' && (
          filteredPos.length === 0 ? (
            <div className="px-5 py-12 text-center text-xs text-slate-500 dark:text-slate-400">
              No Purchase Orders match this filter. Click <strong>Create PO</strong> to create one.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50/70 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-900/80 dark:text-slate-400">
                    <th className="px-5 py-2.5">PO #</th>
                    <th className="px-4 py-2.5">Items &amp; Warehouse</th>
                    <th className="px-4 py-2.5">Supplier</th>
                    <th className="px-4 py-2.5 text-right">Received / Qty</th>
                    <th className="px-4 py-2.5 text-right">Total</th>
                    <th className="px-4 py-2.5">Status</th>
                    <th className="px-5 py-2.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {filteredPos.map((po) => {
                    const lineCount = po.items?.length || 1;
                    return (
                      <tr key={po.id} className="hover:bg-slate-50/80 dark:hover:bg-slate-800/40">
                        <td className="px-5 py-3">
                          <div className="font-mono font-semibold text-slate-900 dark:text-slate-100">
                            {po.poNumber}
                          </div>
                          <div className="font-mono text-[10px] text-slate-400">
                            {po.expectedDelivery ? `ETA ${po.expectedDelivery}` : po.createdAt}
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          <div className="font-medium text-slate-900 dark:text-slate-100">
                            {lineCount > 1 ? (
                              <span>{lineCount} line items</span>
                            ) : (
                              <>
                                <span className="font-mono text-indigo-700 dark:text-indigo-400">
                                  {po.sku}
                                </span>{' '}
                                · {po.skuName}
                              </>
                            )}
                          </div>
                          <div className="text-[11px] text-slate-500 dark:text-slate-400">
                            {po.warehouse} · {po.paymentTerms || 'Net 30'}
                            {po.linkedInvoiceCount > 0 ? ` · ${po.linkedInvoiceCount} bill(s)` : ''}
                          </div>
                        </td>
                        <td className="px-4 py-3 text-slate-700 dark:text-slate-300">{po.supplier}</td>
                        <td className="px-4 py-3 text-right font-mono tabular-nums text-slate-700 dark:text-slate-300">
                          {po.receivedQty ?? (po.status === 'Received' ? po.quantity : 0)} / {po.quantity}
                        </td>
                        <td className="px-4 py-3 text-right font-mono font-semibold tabular-nums text-slate-900 dark:text-slate-100">
                          {money(po.totalEur)}
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`inline-flex rounded-md px-2 py-0.5 text-[11px] font-medium ${
                              PO_BADGE[po.status] || PO_BADGE.Drafted
                            }`}
                          >
                            {po.status}
                          </span>
                        </td>
                        <td className="px-5 py-3">
                          <div className="flex flex-wrap items-center justify-end gap-1.5">
                            {po.status === 'Drafted' && (
                              <>
                                <button
                                  onClick={() => {
                                    setEditingPo(po);
                                    setPoModalOpen(true);
                                  }}
                                  title="Edit Draft PO"
                                  className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                                >
                                  <Edit3 className="h-3 w-3" />
                                </button>
                                <button
                                  disabled={busyKey === `send-${po.id}`}
                                  onClick={() => runBusy(`send-${po.id}`, () => onSendPo(po.id))}
                                  className="inline-flex items-center gap-1 rounded-md bg-indigo-600 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
                                >
                                  <Send className="h-3 w-3" />
                                  Send
                                </button>
                              </>
                            )}
                            {['Drafted', 'Ordered', 'Partially Received'].includes(po.status) && (
                              <button
                                onClick={() => setReceivingPo(po)}
                                className="inline-flex items-center gap-1 rounded-md border border-emerald-200 bg-emerald-50 px-2 py-1 text-[11px] font-medium text-emerald-700 hover:bg-emerald-100 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300"
                              >
                                <PackageCheck className="h-3 w-3" />
                                Receive
                              </button>
                            )}
                            {po.status !== 'Cancelled' && (
                              <button
                                disabled={busyKey === `invpo-${po.id}`}
                                onClick={() =>
                                  runBusy(`invpo-${po.id}`, async () => {
                                    const created = await onCreateInvoiceFromPo(po.id);
                                    setSubTab('invoices');
                                    if (created?.id) setSelectedInvId(created.id);
                                  })
                                }
                                title="Generate AP Invoice from this PO"
                                className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-indigo-50 px-2 py-1 text-[11px] font-medium text-indigo-700 hover:bg-indigo-100 disabled:opacity-60 dark:border-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-300"
                              >
                                <FilePlus2 className="h-3 w-3" />
                                Bill
                              </button>
                            )}
                            <button
                              onClick={() => onDownloadPoPdf(po)}
                              title="Download ReportLab PDF"
                              className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                            >
                              <Download className="h-3 w-3" />
                              PDF
                            </button>
                            {['Drafted', 'Ordered'].includes(po.status) && (
                              <button
                                onClick={() => onCancelPo(po.id)}
                                title="Cancel PO"
                                className="inline-flex items-center rounded-md border border-rose-200 bg-rose-50 px-1.5 py-1 text-[11px] font-medium text-rose-700 hover:bg-rose-100 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300"
                              >
                                <Ban className="h-3 w-3" />
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )
        )}

        {/* AP INVOICES TABLE */}
        {subTab === 'invoices' && (
          filteredInvs.length === 0 ? (
            <div className="px-5 py-12 text-center text-xs text-slate-500 dark:text-slate-400">
              No AP invoices match this filter. Click <strong>Create Invoice</strong> or generate one from any PO.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50/70 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-900/80 dark:text-slate-400">
                    <th className="px-5 py-2.5">Invoice #</th>
                    <th className="px-4 py-2.5">Vendor &amp; Ref</th>
                    <th className="px-4 py-2.5">Due Date</th>
                    <th className="px-4 py-2.5 text-right">Total</th>
                    <th className="px-4 py-2.5 text-right">Balance Due</th>
                    <th className="px-4 py-2.5">Status</th>
                    <th className="px-5 py-2.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {filteredInvs.map((inv) => {
                    const label = inv.isOverdue ? 'Overdue' : inv.status;
                    const canPay =
                      inv.status !== 'Paid' &&
                      inv.status !== 'Void' &&
                      inv.balanceDue > 0.01;
                    return (
                      <tr
                        key={inv.id}
                        onClick={() => setSelectedInvId(inv.id)}
                        className="cursor-pointer hover:bg-slate-50/80 dark:hover:bg-slate-800/40"
                      >
                        <td className="px-5 py-3">
                          <div className="font-mono font-semibold text-slate-900 dark:text-slate-100">
                            {inv.invoiceNumber}
                          </div>
                          <div className="font-mono text-[10px] text-slate-400">
                            {inv.poNumber || inv.shipmentId || 'Manual'}
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          <div className="font-medium text-slate-900 dark:text-slate-100">
                            {inv.vendor}
                          </div>
                          <div className="text-[11px] text-slate-500 dark:text-slate-400">
                            {inv.vendorInvoiceRef ? `Bill #${inv.vendorInvoiceRef} · ` : ''}
                            {inv.warehouse}
                          </div>
                        </td>
                        <td className="px-4 py-3 font-mono text-[11px]">
                          <span className={inv.isOverdue ? 'font-semibold text-rose-600 dark:text-rose-400' : 'text-slate-600 dark:text-slate-400'}>
                            {inv.dueDate}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-right font-mono tabular-nums text-slate-900 dark:text-slate-100">
                          {money(inv.totalAmount, 2)}
                        </td>
                        <td className="px-4 py-3 text-right font-mono font-semibold tabular-nums text-indigo-700 dark:text-indigo-400">
                          {money(inv.balanceDue, 2)}
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`inline-flex rounded-md px-2 py-0.5 text-[11px] font-medium ${
                              INV_BADGE[label] || INV_BADGE.Draft
                            }`}
                          >
                            {label}
                          </span>
                        </td>
                        <td className="px-5 py-3" onClick={(e) => e.stopPropagation()}>
                          <div className="flex items-center justify-end gap-1.5">
                            {canPay && (
                              <button
                                onClick={() => setPayingInv(inv)}
                                className="inline-flex items-center gap-1 rounded-md border border-emerald-200 bg-emerald-50 px-2 py-1 text-[11px] font-medium text-emerald-700 hover:bg-emerald-100 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300"
                              >
                                <CreditCard className="h-3 w-3" />
                                Pay
                              </button>
                            )}
                            <button
                              onClick={() => onDownloadInvoicePdf(inv)}
                              title="Download ReportLab PDF"
                              className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                            >
                              <Download className="h-3 w-3" />
                              PDF
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )
        )}
      </div>

      {/* Modals & Drawer */}
      <CreatePoModal
        open={poModalOpen}
        onClose={() => {
          setPoModalOpen(false);
          setEditingPo(null);
        }}
        initialPo={editingPo}
        inventory={inventory}
        hubs={hubs}
        onSave={async (payload, poId) => {
          if (poId) {
            await onUpdatePo(poId, payload);
          } else {
            await onCreatePo(payload);
          }
        }}
      />

      <ReceivePoModal
        open={Boolean(receivingPo)}
        po={receivingPo}
        onClose={() => setReceivingPo(null)}
        onConfirm={onReceivePo}
      />

      <CreateInvoiceModal
        open={invModalOpen}
        onClose={() => {
          setInvModalOpen(false);
          setEditingInv(null);
        }}
        initialInvoice={editingInv}
        purchaseOrders={purchaseOrders}
        shipments={shipments}
        hubs={hubs}
        onSave={async (payload, invId) => {
          if (invId) {
            await onUpdateInvoice(invId, payload);
          } else {
            const created = await onCreateInvoice(payload);
            setSubTab('invoices');
            if (created?.id) setSelectedInvId(created.id);
          }
        }}
      />

      <InvoiceDetailDrawer
        invoice={selectedInvoice}
        onClose={() => setSelectedInvId(null)}
        onEdit={(inv) => {
          setSelectedInvId(null);
          setEditingInv(inv);
          setInvModalOpen(true);
        }}
        onIssue={onIssueInvoice}
        onRecordPayment={(inv) => setPayingInv(inv)}
        onVoid={onVoidInvoice}
        onDownloadPdf={onDownloadInvoicePdf}
      />

      <RecordPaymentModal
        open={Boolean(payingInv)}
        invoice={payingInv}
        onClose={() => setPayingInv(null)}
        onConfirm={onRecordPayment}
      />
    </div>
  );
}
