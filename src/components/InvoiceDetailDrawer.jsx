import React from 'react';
import {
  Ban,
  CreditCard,
  Download,
  Edit3,
  FileCheck2,
  X,
} from 'lucide-react';

const STATUS_BADGE = {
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

function money(val) {
  return `$${Number(val || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export default function InvoiceDetailDrawer({
  invoice,
  onClose,
  onEdit,
  onIssue,
  onRecordPayment,
  onVoid,
  onDownloadPdf,
}) {
  if (!invoice) return null;

  const badgeLabel = invoice.isOverdue ? 'Overdue' : invoice.status;
  const canPay =
    invoice.status !== 'Paid' &&
    invoice.status !== 'Void' &&
    invoice.balanceDue > 0.01;
  const canVoid = invoice.status !== 'Paid' && invoice.status !== 'Void';

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-[1px]">
      <div className="flex h-full w-full max-w-xl flex-col border-l border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-900">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-slate-200 px-6 py-4 dark:border-slate-800">
          <div>
            <div className="flex items-center gap-2.5">
              <h2 className="font-mono text-base font-bold text-slate-900 dark:text-slate-100">
                {invoice.invoiceNumber}
              </h2>
              <span
                className={`inline-flex rounded-md px-2 py-0.5 text-[11px] font-medium ${
                  STATUS_BADGE[badgeLabel] || STATUS_BADGE.Draft
                }`}
              >
                {badgeLabel}
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              AP Supplier Invoice · {invoice.vendor}
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-5 overflow-y-auto px-6 py-5">
          {/* Metadata Grid */}
          <div className="grid grid-cols-2 gap-3 rounded-xl border border-slate-100 bg-slate-50/80 p-4 text-xs dark:border-slate-800 dark:bg-slate-950/50">
            <div>
              <div className="text-[10px] font-semibold uppercase text-slate-400">Vendor Bill #</div>
              <div className="mt-0.5 font-mono font-medium text-slate-900 dark:text-slate-100">
                {invoice.vendorInvoiceRef || '—'}
              </div>
            </div>
            <div>
              <div className="text-[10px] font-semibold uppercase text-slate-400">Warehouse</div>
              <div className="mt-0.5 font-medium text-slate-900 dark:text-slate-100">
                {invoice.warehouse}
              </div>
            </div>
            <div>
              <div className="text-[10px] font-semibold uppercase text-slate-400">Issue → Due Date</div>
              <div className={`mt-0.5 font-mono font-medium ${invoice.isOverdue ? 'text-rose-600 dark:text-rose-400' : 'text-slate-900 dark:text-slate-100'}`}>
                {invoice.issueDate} → {invoice.dueDate}
              </div>
            </div>
            <div>
              <div className="text-[10px] font-semibold uppercase text-slate-400">Terms</div>
              <div className="mt-0.5 font-medium text-slate-900 dark:text-slate-100">
                {invoice.paymentTerms}
              </div>
            </div>
            <div>
              <div className="text-[10px] font-semibold uppercase text-slate-400">Linked PO</div>
              <div className="mt-0.5 font-mono font-medium text-indigo-600 dark:text-indigo-400">
                {invoice.poNumber || '—'}
              </div>
            </div>
            <div>
              <div className="text-[10px] font-semibold uppercase text-slate-400">Linked Shipment</div>
              <div className="mt-0.5 font-mono font-medium text-slate-900 dark:text-slate-100">
                {invoice.shipmentId || '—'}
              </div>
            </div>
          </div>

          {/* Line items */}
          <div>
            <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Line Items
            </h3>
            <div className="overflow-hidden rounded-lg border border-slate-200 dark:border-slate-800">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-[10px] font-semibold uppercase text-slate-500 dark:bg-slate-950/60 dark:text-slate-400">
                  <tr>
                    <th className="px-3 py-2">Item</th>
                    <th className="px-3 py-2 text-right">Qty</th>
                    <th className="px-3 py-2 text-right">Unit</th>
                    <th className="px-3 py-2 text-right">Total</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {(invoice.items || []).map((it) => (
                    <tr key={it.id}>
                      <td className="px-3 py-2.5">
                        <div className="font-medium text-slate-900 dark:text-slate-100">
                          {it.description}
                        </div>
                        {it.sku && (
                          <div className="font-mono text-[10px] text-slate-400">{it.sku}</div>
                        )}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono">{it.quantity}</td>
                      <td className="px-3 py-2.5 text-right font-mono">{money(it.unitPrice)}</td>
                      <td className="px-3 py-2.5 text-right font-mono font-semibold">
                        {money(it.lineTotal)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Totals */}
          <div className="ml-auto w-full max-w-xs space-y-1.5 rounded-lg border border-slate-100 bg-slate-50/70 p-3.5 text-xs dark:border-slate-800 dark:bg-slate-950/40">
            <div className="flex justify-between text-slate-600 dark:text-slate-400">
              <span>Subtotal</span>
              <span className="font-mono">{money(invoice.subtotal)}</span>
            </div>
            <div className="flex justify-between text-slate-600 dark:text-slate-400">
              <span>Tax ({invoice.taxRate}%)</span>
              <span className="font-mono">{money(invoice.taxAmount)}</span>
            </div>
            <div className="flex justify-between text-slate-600 dark:text-slate-400">
              <span>Freight</span>
              <span className="font-mono">{money(invoice.freightCost)}</span>
            </div>
            {invoice.discount > 0 && (
              <div className="flex justify-between text-emerald-700 dark:text-emerald-400">
                <span>Discount</span>
                <span className="font-mono">-{money(invoice.discount)}</span>
              </div>
            )}
            <div className="flex justify-between border-t border-slate-200 pt-1.5 font-semibold text-slate-900 dark:border-slate-700 dark:text-slate-100">
              <span>Total</span>
              <span className="font-mono">{money(invoice.totalAmount)}</span>
            </div>
            <div className="flex justify-between text-emerald-700 dark:text-emerald-400">
              <span>Paid</span>
              <span className="font-mono">-{money(invoice.amountPaid)}</span>
            </div>
            <div className="flex justify-between border-t border-slate-200 pt-1.5 text-sm font-bold text-indigo-700 dark:border-slate-700 dark:text-indigo-300">
              <span>Balance Due</span>
              <span className="font-mono">{money(invoice.balanceDue)}</span>
            </div>
          </div>

          {/* Payment History */}
          <div>
            <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Payment History ({invoice.payments?.length || 0})
            </h3>
            {(!invoice.payments || invoice.payments.length === 0) ? (
              <div className="rounded-lg border border-dashed border-slate-200 p-3 text-center text-[11px] text-slate-400 dark:border-slate-800">
                No payments recorded yet.
              </div>
            ) : (
              <div className="space-y-2">
                {invoice.payments.map((p) => (
                  <div
                    key={p.id}
                    className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-800"
                  >
                    <div>
                      <div className="font-medium text-slate-900 dark:text-slate-100">
                        {p.method} {p.reference ? `· ${p.reference}` : ''}
                      </div>
                      <div className="font-mono text-[10px] text-slate-400">
                        {p.paidAt} · {p.recordedBy || 'Operator'}
                      </div>
                    </div>
                    <div className="font-mono font-semibold text-emerald-700 dark:text-emerald-400">
                      +{money(p.amount)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {invoice.notes && (
            <div>
              <h3 className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Notes
              </h3>
              <p className="rounded-lg bg-slate-50 p-3 text-xs text-slate-600 dark:bg-slate-950/50 dark:text-slate-300">
                {invoice.notes}
              </p>
            </div>
          )}
        </div>

        {/* Footer Actions */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 bg-slate-50/70 px-6 py-3.5 dark:border-slate-800 dark:bg-slate-950/50">
          <button
            onClick={() => onDownloadPdf(invoice)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          >
            <Download className="h-3.5 w-3.5" />
            Download PDF
          </button>

          <div className="flex flex-wrap items-center gap-2">
            {invoice.status === 'Draft' && (
              <>
                <button
                  onClick={() => onEdit(invoice)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                >
                  <Edit3 className="h-3.5 w-3.5" /> Edit
                </button>
                <button
                  onClick={() => onIssue(invoice.id)}
                  className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-medium text-white hover:bg-indigo-700"
                >
                  <FileCheck2 className="h-3.5 w-3.5" /> Issue Bill
                </button>
              </>
            )}
            {canPay && (
              <button
                onClick={() => onRecordPayment(invoice)}
                className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-2 text-xs font-medium text-white hover:bg-emerald-700"
              >
                <CreditCard className="h-3.5 w-3.5" /> Record Payment
              </button>
            )}
            {canVoid && (
              <button
                onClick={() => onVoid(invoice.id)}
                className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700 hover:bg-rose-100 dark:border-rose-800 dark:bg-rose-950/40 dark:text-rose-300"
              >
                <Ban className="h-3.5 w-3.5" /> Void
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
