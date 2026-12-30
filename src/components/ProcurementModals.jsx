import React, { useEffect, useMemo, useState } from 'react';
import { AlertCircle, Plus, Trash2, X, PackageCheck, CreditCard } from 'lucide-react';

const PAYMENT_TERMS = ['Due on Receipt', 'Net 15', 'Net 30', 'Net 45', 'Net 60'];
const PAYMENT_METHODS = ['ACH', 'Wire', 'Credit Card', 'Check'];

const inputCls =
  'w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 outline-none focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100';
const labelCls = 'mb-1 block text-[11px] font-medium text-slate-600 dark:text-slate-300';

function formatMoney(v) {
  return `$${Number(v || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function CreatePoModal({ open, onClose, initialPo = null, inventory = [], hubs = [], onSave }) {
  const isEdit = Boolean(initialPo);
  const defaultWarehouse = hubs[0]?.name || 'Chicago Midwest Hub';
  const defaultSku = inventory[0];

  const [supplier, setSupplier] = useState('');
  const [warehouse, setWarehouse] = useState(defaultWarehouse);
  const [expectedDelivery, setExpectedDelivery] = useState('');
  const [paymentTerms, setPaymentTerms] = useState('Net 30');
  const [taxAmount, setTaxAmount] = useState('0');
  const [shippingCost, setShippingCost] = useState('0');
  const [notes, setNotes] = useState('');
  const [lines, setLines] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open) return;
    setError('');
    if (initialPo) {
      setSupplier(initialPo.supplier || '');
      setWarehouse(initialPo.warehouse || defaultWarehouse);
      setExpectedDelivery(initialPo.expectedDelivery || '');
      setPaymentTerms(initialPo.paymentTerms || 'Net 30');
      setTaxAmount(String(initialPo.taxAmount || 0));
      setShippingCost(String(initialPo.shippingCost || 0));
      setNotes(initialPo.notes || '');
      setLines(
        (initialPo.items || []).map((ln) => ({
          sku: ln.sku,
          description: ln.description,
          orderedQty: String(ln.orderedQty),
          unitPrice: String(ln.unitPrice),
        }))
      );
    } else {
      const nextWeek = new Date(Date.now() + 5 * 86400000).toISOString().slice(0, 10);
      setSupplier(defaultSku?.supplier || '');
      setWarehouse(defaultSku?.warehouse || defaultWarehouse);
      setExpectedDelivery(nextWeek);
      setPaymentTerms('Net 30');
      setTaxAmount('0');
      setShippingCost('0');
      setNotes('');
      setLines([
        {
          sku: defaultSku?.sku || '',
          description: defaultSku?.name || '',
          orderedQty: defaultSku?.recommendedReorder > 0 ? String(defaultSku.recommendedReorder) : '100',
          unitPrice: defaultSku ? String(defaultSku.unitCost) : '25',
        },
      ]);
    }
  }, [open, initialPo]);

  const subtotal = useMemo(
    () => lines.reduce((acc, l) => acc + (Number(l.orderedQty) || 0) * (Number(l.unitPrice) || 0), 0),
    [lines]
  );
  const grandTotal = subtotal + (Number(taxAmount) || 0) + (Number(shippingCost) || 0);

  if (!open) return null;

  const updateLine = (idx, field, val) => {
    setLines((prev) =>
      prev.map((ln, i) => {
        if (i !== idx) return ln;
        if (field === 'sku') {
          const match = inventory.find((it) => it.sku === val);
          if (match && !supplier) setSupplier(match.supplier);
          return {
            ...ln,
            sku: val,
            description: match ? match.name : ln.description,
            unitPrice: match ? String(match.unitCost) : ln.unitPrice,
          };
        }
        return { ...ln, [field]: val };
      })
    );
  };

  const addLine = () => {
    const unused = inventory.find((it) => !lines.some((l) => l.sku === it.sku)) || inventory[0];
    setLines((prev) => [
      ...prev,
      {
        sku: unused?.sku || '',
        description: unused?.name || '',
        orderedQty: '50',
        unitPrice: unused ? String(unused.unitCost) : '20',
      },
    ]);
  };

  const removeLine = (idx) => {
    if (lines.length <= 1) return;
    setLines((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!supplier.trim()) return setError('Supplier is required.');
    const cleaned = lines
      .map((l) => ({
        sku: (l.sku || '').trim().toUpperCase(),
        description: (l.description || '').trim(),
        orderedQty: Number(l.orderedQty) || 0,
        unitPrice: Number(l.unitPrice) || 0,
      }))
      .filter((l) => l.sku && l.orderedQty > 0 && l.unitPrice > 0);
    if (!cleaned.length) return setError('Add at least one valid line item.');

    setSubmitting(true);
    try {
      await onSave(
        {
          supplier: supplier.trim(),
          warehouse,
          expectedDelivery: expectedDelivery || null,
          paymentTerms,
          taxAmount: Math.max(0, Number(taxAmount) || 0),
          shippingCost: Math.max(0, Number(shippingCost) || 0),
          notes: notes.trim() || null,
          items: cleaned,
        },
        initialPo?.id || null
      );
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to save Purchase Order');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
      <div className="flex max-h-[92vh] w-full max-w-2xl flex-col rounded-xl border border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div>
            <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
              {isEdit ? `Edit ${initialPo.poNumber}` : 'Create Purchase Order'}
            </h3>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Multi-line supplier order linked directly to warehouse stock &amp; AP billing
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex-1 space-y-4 overflow-y-auto p-5">
          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-800/60 dark:bg-rose-950/40 dark:text-rose-300">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className={labelCls}>Supplier</label>
              <input
                value={supplier}
                onChange={(e) => setSupplier(e.target.value)}
                placeholder="e.g. SoundWave Wholesale"
                className={inputCls}
                required
              />
            </div>
            <div>
              <label className={labelCls}>Deliver To Warehouse</label>
              <select value={warehouse} onChange={(e) => setWarehouse(e.target.value)} className={inputCls}>
                {hubs.map((h) => (
                  <option key={h.id} value={h.name}>
                    {h.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className={labelCls}>Expected Delivery</label>
              <input
                type="date"
                value={expectedDelivery}
                onChange={(e) => setExpectedDelivery(e.target.value)}
                className={`${inputCls} font-mono`}
              />
            </div>
            <div>
              <label className={labelCls}>Payment Terms</label>
              <select value={paymentTerms} onChange={(e) => setPaymentTerms(e.target.value)} className={inputCls}>
                {PAYMENT_TERMS.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Line items */}
          <div>
            <div className="mb-2 flex items-center justify-between">
              <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Line Items
              </label>
              <button
                type="button"
                onClick={addLine}
                className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-indigo-50 px-2 py-1 text-[11px] font-medium text-indigo-700 hover:bg-indigo-100 dark:border-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-300"
              >
                <Plus className="h-3 w-3" /> Add Line
              </button>
            </div>
            <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50/70 p-2.5 dark:border-slate-800 dark:bg-slate-950/40">
              {lines.map((ln, idx) => (
                <div key={idx} className="grid grid-cols-12 items-center gap-2">
                  <select
                    value={ln.sku}
                    onChange={(e) => updateLine(idx, 'sku', e.target.value)}
                    className={`${inputCls} col-span-4 font-mono`}
                  >
                    {inventory.map((it) => (
                      <option key={it.sku} value={it.sku}>
                        {it.sku} — {it.name}
                      </option>
                    ))}
                  </select>
                  <input
                    value={ln.description}
                    onChange={(e) => updateLine(idx, 'description', e.target.value)}
                    placeholder="Description"
                    className={`${inputCls} col-span-3`}
                  />
                  <input
                    type="number"
                    min={1}
                    value={ln.orderedQty}
                    onChange={(e) => updateLine(idx, 'orderedQty', e.target.value)}
                    placeholder="Qty"
                    className={`${inputCls} col-span-2 font-mono text-right`}
                  />
                  <input
                    type="number"
                    min={0.01}
                    step="0.01"
                    value={ln.unitPrice}
                    onChange={(e) => updateLine(idx, 'unitPrice', e.target.value)}
                    placeholder="Unit $"
                    className={`${inputCls} col-span-2 font-mono text-right`}
                  />
                  <button
                    type="button"
                    onClick={() => removeLine(idx)}
                    disabled={lines.length <= 1}
                    className="col-span-1 flex justify-center rounded-md p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-30 dark:hover:bg-rose-950/40"
                    title="Remove line"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className={labelCls}>Tax ($)</label>
              <input
                type="number"
                min={0}
                step="0.01"
                value={taxAmount}
                onChange={(e) => setTaxAmount(e.target.value)}
                className={`${inputCls} font-mono`}
              />
            </div>
            <div>
              <label className={labelCls}>Shipping / Freight ($)</label>
              <input
                type="number"
                min={0}
                step="0.01"
                value={shippingCost}
                onChange={(e) => setShippingCost(e.target.value)}
                className={`${inputCls} font-mono`}
              />
            </div>
            <div className="flex flex-col justify-end rounded-lg bg-indigo-50/70 px-3 py-2 text-right dark:bg-indigo-950/40">
              <span className="text-[10px] font-medium uppercase text-slate-500 dark:text-slate-400">
                Total PO Value
              </span>
              <span className="font-mono text-base font-bold text-indigo-700 dark:text-indigo-300">
                {formatMoney(grandTotal)}
              </span>
            </div>
          </div>

          <div>
            <label className={labelCls}>Notes / Delivery Instructions</label>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Optional dock hours, pallet specs, or urgency note…"
              className={inputCls}
            />
          </div>

          <div className="flex items-center justify-end gap-2 border-t border-slate-100 pt-3.5 dark:border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-200 px-3.5 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {submitting ? 'Saving…' : isEdit ? 'Save Changes' : 'Create Draft PO'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function ReceivePoModal({ open, po, onClose, onConfirm }) {
  const [qtys, setQtys] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open || !po) return;
    setError('');
    const init = {};
    (po.items || []).forEach((ln) => {
      init[ln.id || ln.sku] = String(Math.max(0, (ln.orderedQty || 0) - (ln.receivedQty || 0)));
    });
    setQtys(init);
  }, [open, po]);

  if (!open || !po) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    const lines = (po.items || []).map((ln) => ({
      itemId: ln.id || undefined,
      sku: ln.sku,
      receivedQty: Math.max(0, Number(qtys[ln.id || ln.sku]) || 0),
    }));
    if (!lines.some((l) => l.receivedQty > 0)) {
      return setError('Enter at least 1 unit to receive.');
    }
    setSubmitting(true);
    try {
      await onConfirm(po.id, lines);
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to receive PO stock');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
      <div className="w-full max-w-lg rounded-xl border border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div>
            <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
              Receive Stock · {po.poNumber}
            </h3>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Enter received quantities per line (supports partial dock deliveries)
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-5">
          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300">
              {error}
            </div>
          )}

          <div className="space-y-2.5">
            {(po.items || []).map((ln) => {
              const key = ln.id || ln.sku;
              const remaining = Math.max(0, (ln.orderedQty || 0) - (ln.receivedQty || 0));
              return (
                <div
                  key={key}
                  className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 p-3 dark:border-slate-800"
                >
                  <div className="min-w-0">
                    <div className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                      <span className="font-mono text-indigo-600 dark:text-indigo-400">{ln.sku}</span>{' '}
                      · {ln.description}
                    </div>
                    <div className="mt-0.5 font-mono text-[10px] text-slate-500 dark:text-slate-400">
                      Ordered: {ln.orderedQty} · Already received: {ln.receivedQty || 0} · Remaining: {remaining}
                    </div>
                  </div>
                  <input
                    type="number"
                    min={0}
                    max={remaining}
                    disabled={remaining === 0}
                    value={qtys[key] ?? '0'}
                    onChange={(e) => setQtys((prev) => ({ ...prev, [key]: e.target.value }))}
                    className={`${inputCls} w-24 shrink-0 text-right font-mono`}
                  />
                </div>
              );
            })}
          </div>

          <div className="flex items-center justify-end gap-2 border-t border-slate-100 pt-3.5 dark:border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-200 px-3.5 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
            >
              <PackageCheck className="h-3.5 w-3.5" />
              {submitting ? 'Updating Stock…' : 'Confirm Receipt'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function CreateInvoiceModal({
  open,
  onClose,
  initialInvoice = null,
  purchaseOrders = [],
  shipments = [],
  hubs = [],
  onSave,
}) {
  const isEdit = Boolean(initialInvoice);
  const defaultWarehouse = hubs[0]?.name || 'Chicago Midwest Hub';

  const [sourcePoId, setSourcePoId] = useState('');
  const [vendor, setVendor] = useState('');
  const [vendorInvoiceRef, setVendorInvoiceRef] = useState('');
  const [shipmentId, setShipmentId] = useState('');
  const [warehouse, setWarehouse] = useState(defaultWarehouse);
  const [issueDate, setIssueDate] = useState('');
  const [dueDate, setDueDate] = useState('');
  const [paymentTerms, setPaymentTerms] = useState('Net 30');
  const [taxRate, setTaxRate] = useState('0');
  const [freightCost, setFreightCost] = useState('0');
  const [discount, setDiscount] = useState('0');
  const [notes, setNotes] = useState('');
  const [lines, setLines] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open) return;
    setError('');
    const today = new Date().toISOString().slice(0, 10);
    const in30 = new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10);
    if (initialInvoice) {
      setSourcePoId(initialInvoice.poId ? String(initialInvoice.poId) : '');
      setVendor(initialInvoice.vendor || '');
      setVendorInvoiceRef(initialInvoice.vendorInvoiceRef || '');
      setShipmentId(initialInvoice.shipmentId || '');
      setWarehouse(initialInvoice.warehouse || defaultWarehouse);
      setIssueDate(initialInvoice.issueDate || today);
      setDueDate(initialInvoice.dueDate || in30);
      setPaymentTerms(initialInvoice.paymentTerms || 'Net 30');
      setTaxRate(String(initialInvoice.taxRate || 0));
      setFreightCost(String(initialInvoice.freightCost || 0));
      setDiscount(String(initialInvoice.discount || 0));
      setNotes(initialInvoice.notes || '');
      setLines(
        (initialInvoice.items || []).map((it) => ({
          sku: it.sku || '',
          description: it.description,
          quantity: String(it.quantity),
          unitPrice: String(it.unitPrice),
        }))
      );
    } else {
      setSourcePoId('');
      setVendor('');
      setVendorInvoiceRef('');
      setShipmentId('');
      setWarehouse(defaultWarehouse);
      setIssueDate(today);
      setDueDate(in30);
      setPaymentTerms('Net 30');
      setTaxRate('0');
      setFreightCost('0');
      setDiscount('0');
      setNotes('');
      setLines([{ sku: '', description: '', quantity: '1', unitPrice: '0' }]);
    }
  }, [open, initialInvoice]);

  const subtotal = useMemo(
    () => lines.reduce((acc, l) => acc + (Number(l.quantity) || 0) * (Number(l.unitPrice) || 0), 0),
    [lines]
  );
  const taxAmount = subtotal * ((Number(taxRate) || 0) / 100);
  const totalAmount = Math.max(0, subtotal + taxAmount + (Number(freightCost) || 0) - (Number(discount) || 0));

  if (!open) return null;

  const handlePrefillPo = (poIdStr) => {
    setSourcePoId(poIdStr);
    const po = purchaseOrders.find((p) => String(p.id) === poIdStr);
    if (!po) return;
    setVendor(po.supplier);
    setVendorInvoiceRef(`BILL-${po.poNumber}`);
    setWarehouse(po.warehouse || defaultWarehouse);
    setPaymentTerms(po.paymentTerms || 'Net 30');
    setFreightCost(String(po.shippingCost || 0));
    setShipmentId(po.linkedShipmentIds?.[0] || '');
    const sub = (po.items || []).reduce((a, b) => a + Number(b.lineTotal || 0), 0);
    setTaxRate(po.taxAmount > 0 && sub > 0 ? String(((po.taxAmount / sub) * 100).toFixed(1)) : '0');
    setLines(
      (po.items || []).map((ln) => ({
        sku: ln.sku,
        description: ln.description,
        quantity: String(ln.orderedQty),
        unitPrice: String(ln.unitPrice),
      }))
    );
  };

  const updateLine = (idx, field, val) => {
    setLines((prev) => prev.map((l, i) => (i === idx ? { ...l, [field]: val } : l)));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!vendor.trim()) return setError('Vendor name is required.');
    const cleaned = lines
      .map((l) => ({
        sku: (l.sku || '').trim().toUpperCase() || null,
        description: (l.description || '').trim(),
        quantity: Number(l.quantity) || 0,
        unitPrice: Number(l.unitPrice) || 0,
      }))
      .filter((l) => l.description && l.quantity > 0);
    if (!cleaned.length) return setError('Add at least one valid line item with description and qty.');

    setSubmitting(true);
    try {
      await onSave(
        {
          vendor: vendor.trim(),
          vendorInvoiceRef: vendorInvoiceRef.trim() || null,
          poId: sourcePoId ? Number(sourcePoId) : null,
          shipmentId: shipmentId.trim() || null,
          warehouse,
          issueDate,
          dueDate,
          paymentTerms,
          taxRate: Math.max(0, Number(taxRate) || 0),
          freightCost: Math.max(0, Number(freightCost) || 0),
          discount: Math.max(0, Number(discount) || 0),
          notes: notes.trim() || null,
          items: cleaned,
        },
        initialInvoice?.id || null
      );
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to save AP invoice');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
      <div className="flex max-h-[92vh] w-full max-w-2xl flex-col rounded-xl border border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div>
            <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
              {isEdit ? `Edit ${initialInvoice.invoiceNumber}` : 'Create AP Supplier Invoice'}
            </h3>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Record a supplier bill manually or auto-fill directly from a Purchase Order
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex-1 space-y-4 overflow-y-auto p-5">
          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {!isEdit && purchaseOrders.length > 0 && (
            <div className="rounded-lg border border-indigo-100 bg-indigo-50/50 p-3 dark:border-indigo-900/50 dark:bg-indigo-950/30">
              <label className="mb-1 block text-[11px] font-medium text-indigo-700 dark:text-indigo-300">
                Optional: Auto-fill from Purchase Order
              </label>
              <select
                value={sourcePoId}
                onChange={(e) => handlePrefillPo(e.target.value)}
                className={inputCls}
              >
                <option value="">— Manual invoice entry —</option>
                {purchaseOrders
                  .filter((p) => p.status !== 'Cancelled')
                  .map((p) => (
                    <option key={p.id} value={String(p.id)}>
                      {p.poNumber} · {p.supplier} · {formatMoney(p.totalEur)} ({p.status})
                    </option>
                  ))}
              </select>
            </div>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <label className={labelCls}>Vendor / Supplier</label>
              <input
                value={vendor}
                onChange={(e) => setVendor(e.target.value)}
                placeholder="e.g. SoundWave Wholesale"
                className={inputCls}
                required
              />
            </div>
            <div>
              <label className={labelCls}>Vendor Bill #</label>
              <input
                value={vendorInvoiceRef}
                onChange={(e) => setVendorInvoiceRef(e.target.value)}
                placeholder="e.g. SW-90412"
                className={`${inputCls} font-mono`}
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div>
              <label className={labelCls}>Warehouse</label>
              <select value={warehouse} onChange={(e) => setWarehouse(e.target.value)} className={inputCls}>
                {hubs.map((h) => (
                  <option key={h.id} value={h.name}>
                    {h.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className={labelCls}>Issue Date</label>
              <input
                type="date"
                value={issueDate}
                onChange={(e) => setIssueDate(e.target.value)}
                className={`${inputCls} font-mono`}
              />
            </div>
            <div>
              <label className={labelCls}>Due Date</label>
              <input
                type="date"
                value={dueDate}
                onChange={(e) => setDueDate(e.target.value)}
                className={`${inputCls} font-mono`}
              />
            </div>
            <div>
              <label className={labelCls}>Linked Shipment</label>
              <select value={shipmentId} onChange={(e) => setShipmentId(e.target.value)} className={`${inputCls} font-mono`}>
                <option value="">None</option>
                {shipments.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.id}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Line items */}
          <div>
            <div className="mb-2 flex items-center justify-between">
              <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Invoice Line Items
              </label>
              <button
                type="button"
                onClick={() =>
                  setLines((prev) => [...prev, { sku: '', description: '', quantity: '1', unitPrice: '0' }])
                }
                className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-indigo-50 px-2 py-1 text-[11px] font-medium text-indigo-700 hover:bg-indigo-100 dark:border-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-300"
              >
                <Plus className="h-3 w-3" /> Add Line
              </button>
            </div>
            <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50/70 p-2.5 dark:border-slate-800 dark:bg-slate-950/40">
              {lines.map((ln, idx) => (
                <div key={idx} className="grid grid-cols-12 items-center gap-2">
                  <input
                    value={ln.sku}
                    onChange={(e) => updateLine(idx, 'sku', e.target.value)}
                    placeholder="SKU"
                    className={`${inputCls} col-span-2 font-mono uppercase`}
                  />
                  <input
                    value={ln.description}
                    onChange={(e) => updateLine(idx, 'description', e.target.value)}
                    placeholder="Item / service description"
                    className={`${inputCls} col-span-5`}
                    required
                  />
                  <input
                    type="number"
                    min={1}
                    value={ln.quantity}
                    onChange={(e) => updateLine(idx, 'quantity', e.target.value)}
                    placeholder="Qty"
                    className={`${inputCls} col-span-2 text-right font-mono`}
                  />
                  <input
                    type="number"
                    min={0}
                    step="0.01"
                    value={ln.unitPrice}
                    onChange={(e) => updateLine(idx, 'unitPrice', e.target.value)}
                    placeholder="Unit $"
                    className={`${inputCls} col-span-2 text-right font-mono`}
                  />
                  <button
                    type="button"
                    onClick={() => lines.length > 1 && setLines((p) => p.filter((_, i) => i !== idx))}
                    disabled={lines.length <= 1}
                    className="col-span-1 flex justify-center rounded-md p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-30"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div>
              <label className={labelCls}>Tax Rate (%)</label>
              <input
                type="number"
                min={0}
                max={100}
                step="0.1"
                value={taxRate}
                onChange={(e) => setTaxRate(e.target.value)}
                className={`${inputCls} font-mono`}
              />
            </div>
            <div>
              <label className={labelCls}>Freight ($)</label>
              <input
                type="number"
                min={0}
                step="0.01"
                value={freightCost}
                onChange={(e) => setFreightCost(e.target.value)}
                className={`${inputCls} font-mono`}
              />
            </div>
            <div>
              <label className={labelCls}>Discount ($)</label>
              <input
                type="number"
                min={0}
                step="0.01"
                value={discount}
                onChange={(e) => setDiscount(e.target.value)}
                className={`${inputCls} font-mono`}
              />
            </div>
            <div className="flex flex-col justify-end rounded-lg bg-indigo-50/70 px-3 py-2 text-right dark:bg-indigo-950/40">
              <span className="text-[10px] font-medium uppercase text-slate-500 dark:text-slate-400">
                Invoice Total
              </span>
              <span className="font-mono text-base font-bold text-indigo-700 dark:text-indigo-300">
                {formatMoney(totalAmount)}
              </span>
            </div>
          </div>

          <div>
            <label className={labelCls}>Notes</label>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Optional AP note, remittance instructions, or reference…"
              className={inputCls}
            />
          </div>

          <div className="flex items-center justify-end gap-2 border-t border-slate-100 pt-3.5 dark:border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-200 px-3.5 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {submitting ? 'Saving…' : isEdit ? 'Save Draft' : 'Save Draft Invoice'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function RecordPaymentModal({ open, invoice, onClose, onConfirm }) {
  const [amount, setAmount] = useState('');
  const [method, setMethod] = useState('ACH');
  const [reference, setReference] = useState('');
  const [paidAt, setPaidAt] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open || !invoice) return;
    setError('');
    setAmount(String(Number(invoice.balanceDue || 0).toFixed(2)));
    setMethod('ACH');
    setReference('');
    setPaidAt(new Date().toISOString().slice(0, 10));
  }, [open, invoice]);

  if (!open || !invoice) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    const num = Number(amount);
    if (!num || num <= 0) return setError('Enter a valid positive payment amount.');
    setSubmitting(true);
    try {
      await onConfirm(invoice.id, {
        amount: num,
        method,
        reference: reference.trim() || null,
        paidAt,
      });
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to record payment');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <div>
            <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
              Record Payment · {invoice.invoiceNumber}
            </h3>
            <p className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
              Balance due: {formatMoney(invoice.balanceDue)}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3.5 p-5">
          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300">
              {error}
            </div>
          )}

          <div>
            <label className={labelCls}>Amount (USD)</label>
            <input
              type="number"
              min={0.01}
              max={invoice.balanceDue}
              step="0.01"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              className={`${inputCls} font-mono`}
              required
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className={labelCls}>Payment Method</label>
              <select value={method} onChange={(e) => setMethod(e.target.value)} className={inputCls}>
                {PAYMENT_METHODS.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className={labelCls}>Payment Date</label>
              <input
                type="date"
                value={paidAt}
                onChange={(e) => setPaidAt(e.target.value)}
                className={`${inputCls} font-mono`}
                required
              />
            </div>
          </div>

          <div>
            <label className={labelCls}>Reference / Confirmation #</label>
            <input
              value={reference}
              onChange={(e) => setReference(e.target.value)}
              placeholder="e.g. ACH-842109"
              className={`${inputCls} font-mono`}
            />
          </div>

          <div className="flex items-center justify-end gap-2 border-t border-slate-100 pt-3.5 dark:border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-200 px-3.5 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-medium text-white hover:bg-emerald-700 disabled:opacity-60"
            >
              <CreditCard className="h-3.5 w-3.5" />
              {submitting ? 'Recording…' : 'Record Payment'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
