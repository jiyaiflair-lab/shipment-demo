import React, { useState } from 'react';
import {
  X,
  Sparkles,
  Thermometer,
  CloudRain,
  Clock,
  ShieldAlert,
  ArrowRight,
  CheckCircle2,
  FastForward,
  PackageCheck,
} from 'lucide-react';
import { AiBadge, RiskScoreBar, StatusPill, formatCurrency } from './ui';

export default function ShipmentDrawer({
  shipment,
  onClose,
  onInspectRisk,
  onAskCopilot,
  onAdvanceShipment,
  onDeliverShipment,
}) {
  const [busyAction, setBusyAction] = useState(null);
  if (!shipment) return null;

  const runAction = async (type, fn) => {
    if (!fn || busyAction) return;
    setBusyAction(type);
    try {
      await fn(shipment.id);
    } finally {
      setBusyAction(null);
    }
  };

  return (
    <div className="fixed inset-0 z-[1100] flex justify-end bg-slate-900/35 backdrop-blur-[1px] dark:bg-slate-950/65">
      <div className="flex h-full w-full max-w-lg flex-col border-l border-slate-200 bg-white shadow-drawer dark:border-slate-800 dark:bg-slate-900">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-slate-200 px-6 py-4 dark:border-slate-800">
          <div>
            <div className="flex items-center gap-2.5">
              <span className="font-mono text-base font-semibold text-slate-900 dark:text-slate-100">
                {shipment.id}
              </span>
              <StatusPill status={shipment.status} />
            </div>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              {shipment.cargo} · {shipment.origin} → {shipment.destination}
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-6 overflow-y-auto px-6 py-5">
          {/* AI Summary Box */}
          <div className="rounded-xl border border-indigo-200/80 bg-indigo-50/50 p-4 dark:border-indigo-900/60 dark:bg-indigo-950/35">
            <div className="flex items-center justify-between">
              <AiBadge label={`AI Delay Forecast · ${shipment.confidence}% conf.`} />
              <RiskScoreBar score={shipment.riskScore} />
            </div>
            <p className="mt-2.5 text-xs leading-relaxed text-slate-700 dark:text-slate-300">
              {shipment.aiSummary}
            </p>
            <div className="mt-3 grid grid-cols-2 gap-3 border-t border-indigo-100 pt-3 text-xs dark:border-indigo-900/50">
              <div>
                <span className="text-[11px] text-slate-500 dark:text-slate-400">
                  Planned ETA
                </span>
                <p className="font-mono font-medium text-slate-800 dark:text-slate-200">
                  {shipment.plannedEta}
                </p>
              </div>
              <div>
                <span className="text-[11px] text-indigo-700 dark:text-indigo-300">
                  AI Predicted ETA
                </span>
                <p className="font-mono font-semibold text-indigo-950 dark:text-indigo-200">
                  {shipment.predictedEta}
                </p>
              </div>
            </div>
          </div>

          {/* Operational Metadata */}
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800 dark:bg-slate-950/40">
              <div className="flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400">
                <Thermometer className="h-3.5 w-3.5 text-slate-400 dark:text-slate-500" />
                Cargo Condition
              </div>
              <p className="mt-1 font-medium text-slate-900 dark:text-slate-100">
                {shipment.temperature}
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800 dark:bg-slate-950/40">
              <div className="flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400">
                <CloudRain className="h-3.5 w-3.5 text-slate-400 dark:text-slate-500" />
                Corridor Signal
              </div>
              <p className="mt-1 font-medium text-slate-900 dark:text-slate-100">
                {shipment.weatherSignal}
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800 dark:bg-slate-950/40">
              <div className="flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400">
                <Clock className="h-3.5 w-3.5 text-slate-400 dark:text-slate-500" />
                Carrier &amp; Order
              </div>
              <p className="mt-1 font-medium text-slate-900 dark:text-slate-100">
                {shipment.carrier} ({shipment.orderRef})
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800 dark:bg-slate-950/40">
              <div className="flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400">
                <ShieldAlert className="h-3.5 w-3.5 text-slate-400 dark:text-slate-500" />
                Shipment Value
              </div>
              <p className="mt-1 font-mono font-medium text-slate-900 dark:text-slate-100">
                {formatCurrency(shipment.valueEur)}
              </p>
            </div>
            {shipment.sku && (
              <div className="col-span-2 flex items-center justify-between rounded-lg border border-indigo-200/80 bg-indigo-50/40 px-3 py-2.5 dark:border-indigo-900/60 dark:bg-indigo-950/25">
                <div>
                  <span className="text-[11px] text-slate-500 dark:text-slate-400">
                    Linked Inventory
                  </span>
                  <p className="mt-0.5 font-mono text-xs font-semibold text-slate-900 dark:text-slate-100">
                    {shipment.sku}
                    {shipment.quantity ? ` · ${shipment.quantity.toLocaleString()} units` : ''}
                  </p>
                </div>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                    shipment.inventoryApplied
                      ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                      : 'bg-indigo-100 text-indigo-700 dark:bg-indigo-900/60 dark:text-indigo-300'
                  }`}
                >
                  {shipment.inventoryApplied ? 'Stock Updated ✓' : 'Inbound Pending'}
                </span>
              </div>
            )}
          </div>

          {/* Milestone Stepper */}
          <div>
            <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Transit Milestones
            </h3>
            <div className="space-y-4 border-l-2 border-slate-200 pl-4 dark:border-slate-700">
              {shipment.milestones.map((m, idx) => (
                <div key={idx} className="relative">
                  <span
                    className={`absolute -left-[23px] top-0.5 flex h-3.5 w-3.5 items-center justify-center rounded-full border-2 border-white dark:border-slate-900 ${
                      m.state === 'done'
                        ? 'bg-emerald-500'
                        : m.state === 'active'
                        ? 'bg-indigo-600 ring-4 ring-indigo-100 dark:ring-indigo-950'
                        : 'bg-slate-300 dark:bg-slate-600'
                    }`}
                  />
                  <div className="flex items-center justify-between gap-2">
                    <p
                      className={`text-xs font-medium ${
                        m.state === 'upcoming'
                          ? 'text-slate-500 dark:text-slate-400'
                          : 'text-slate-900 dark:text-slate-100'
                      }`}
                    >
                      {m.label}
                    </p>
                    <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                      {m.time}
                    </span>
                  </div>
                </div>
              ))}
            </div>

            {shipment.status !== 'Delivered' && (onAdvanceShipment || onDeliverShipment) && (
              <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
                {onAdvanceShipment && (
                  <button
                    type="button"
                    disabled={Boolean(busyAction)}
                    onClick={() => runAction('advance', onAdvanceShipment)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-60 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
                  >
                    <FastForward className="h-3.5 w-3.5 text-indigo-600 dark:text-indigo-400" />
                    {busyAction === 'advance' ? 'Advancing…' : 'Advance Checkpoint'}
                  </button>
                )}
                {onDeliverShipment && (
                  <button
                    type="button"
                    disabled={Boolean(busyAction)}
                    onClick={() => runAction('deliver', onDeliverShipment)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-medium text-emerald-700 transition hover:bg-emerald-100 disabled:cursor-not-allowed disabled:opacity-60 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300 dark:hover:bg-emerald-900/50"
                  >
                    <PackageCheck className="h-3.5 w-3.5" />
                    {busyAction === 'deliver' ? 'Marking…' : 'Mark Delivered'}
                  </button>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Footer Actions */}
        <div className="flex items-center justify-between gap-3 border-t border-slate-200 bg-slate-50 px-6 py-3.5 dark:border-slate-800 dark:bg-slate-950/60">
          <button
            onClick={() =>
              onAskCopilot(
                `Explain delay risks and SLA options for ${shipment.id} (${shipment.cargo}).`
              )
            }
            className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-white px-3 py-2 text-xs font-medium text-indigo-700 hover:bg-indigo-50 dark:border-indigo-800/70 dark:bg-slate-800 dark:text-indigo-300 dark:hover:bg-slate-700"
          >
            <Sparkles className="h-3.5 w-3.5" />
            Ask Copilot
          </button>

          {shipment.mitigations?.length > 0 ? (
            <button
              onClick={() => onInspectRisk(shipment)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800 dark:bg-indigo-600 dark:hover:bg-indigo-500"
            >
              Simulate Mitigation
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          ) : (
            <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 dark:text-emerald-400">
              <CheckCircle2 className="h-4 w-4" />
              No intervention needed
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
