import React, { useMemo, useState } from 'react';
import { Truck, Ship, Plane, ArrowUpRight, Sparkles, Plus, Upload } from 'lucide-react';
import { RiskScoreBar, StatusPill, formatCurrency } from './ui';
import { NewShipmentModal, ImportCsvModal } from './ShipmentModals';

const FILTER_TABS = ['All', 'In Transit', 'At Risk', 'Delayed', 'Mitigated', 'Delivered'];

function ModeIcon({ mode }) {
  if (mode === 'Ocean') return <Ship className="h-3.5 w-3.5 text-slate-500 dark:text-slate-400" />;
  if (mode === 'Air') return <Plane className="h-3.5 w-3.5 text-slate-500 dark:text-slate-400" />;
  return <Truck className="h-3.5 w-3.5 text-slate-500 dark:text-slate-400" />;
}

export default function ShipmentsView({
  shipments,
  hubs = [],
  inventory = [],
  backendConnected = false,
  searchQuery,
  onSelectShipment,
  onCreateShipment,
  onImportShipmentsCsv,
}) {
  const [statusFilter, setStatusFilter] = useState('All');
  const [newOpen, setNewOpen] = useState(false);
  const [csvOpen, setCsvOpen] = useState(false);

  const filtered = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return shipments.filter((s) => {
      if (statusFilter !== 'All' && s.status !== statusFilter) return false;
      if (!q) return true;
      const hay = `${s.id} ${s.orderRef} ${s.cargo} ${s.category} ${s.origin} ${s.destination} ${s.carrier} ${s.status}`.toLowerCase();
      const tokens = q
        .split(/\s+/)
        .filter((t) => !['to', 'from', 'in', 'with', 'show'].includes(t));
      return tokens.every((tok) => hay.includes(tok));
    });
  }, [shipments, statusFilter, searchQuery]);

  return (
    <div className="space-y-4">
      {/* Filter Pills */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5 rounded-lg border border-slate-200 bg-white p-1 dark:border-slate-800 dark:bg-slate-900">
          {FILTER_TABS.map((tab) => {
            const active = statusFilter === tab;
            const count =
              tab === 'All'
                ? shipments.length
                : shipments.filter((s) => s.status === tab).length;
            return (
              <button
                key={tab}
                onClick={() => setStatusFilter(tab)}
                className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                  active
                    ? 'bg-slate-900 text-white dark:bg-slate-800 dark:text-slate-50'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/60 dark:hover:text-slate-100'
                }`}
              >
                {tab}{' '}
                <span
                  className={`ml-1 font-mono text-[11px] ${
                    active ? 'text-slate-300 dark:text-slate-400' : 'text-slate-400 dark:text-slate-500'
                  }`}
                >
                  {count}
                </span>
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Showing{' '}
            <span className="font-mono font-medium text-slate-800 dark:text-slate-200">
              {filtered.length}
            </span>{' '}
            shipments · Click a row for milestone timeline
          </p>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setCsvOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              <Upload className="h-3.5 w-3.5" />
              Import CSV
            </button>
            <button
              onClick={() => setNewOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white transition hover:bg-indigo-700"
            >
              <Plus className="h-3.5 w-3.5" />
              New Shipment
            </button>
          </div>
        </div>
      </div>

      {/* Shipment Ledger Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-card dark:border-slate-800 dark:bg-slate-900">
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50/80 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-900/80 dark:text-slate-400">
                <th className="px-4 py-3">Shipment</th>
                <th className="px-4 py-3">Cargo &amp; Carrier</th>
                <th className="px-4 py-3">Corridor</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Planned ETA</th>
                <th className="px-4 py-3">
                  <span className="inline-flex items-center gap-1 text-indigo-700 dark:text-indigo-400">
                    <Sparkles className="h-3 w-3" /> AI Predicted ETA
                  </span>
                </th>
                <th className="px-4 py-3">ML Risk</th>
                <th className="px-4 py-3 text-right">Value</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {filtered.map((s) => (
                <tr
                  key={s.id}
                  onClick={() => onSelectShipment(s)}
                  className="cursor-pointer transition hover:bg-slate-50/90 dark:hover:bg-slate-800/50"
                >
                  <td className="px-4 py-3.5">
                    <div className="font-mono font-semibold text-slate-900 dark:text-slate-100">
                      {s.id}
                    </div>
                    <div className="font-mono text-[11px] text-slate-400 dark:text-slate-500">
                      {s.orderRef}
                    </div>
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="font-medium text-slate-900 dark:text-slate-100">
                      {s.cargo}
                    </div>
                    <div className="mt-0.5 flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400">
                      <ModeIcon mode={s.mode} />
                      <span>
                        {s.mode} · {s.carrier}
                      </span>
                    </div>
                  </td>
                  <td className="px-4 py-3.5 text-slate-700 dark:text-slate-300">
                    <span>{s.origin}</span>
                    <span className="mx-1.5 text-slate-400 dark:text-slate-500">→</span>
                    <span className="font-medium text-slate-900 dark:text-slate-100">
                      {s.destination}
                    </span>
                  </td>
                  <td className="px-4 py-3.5">
                    <StatusPill status={s.status} />
                  </td>
                  <td className="px-4 py-3.5 font-mono text-slate-600 tabular-nums dark:text-slate-400">
                    {s.plannedEta}
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="font-mono font-medium text-slate-900 tabular-nums dark:text-slate-100">
                      {s.predictedEta}
                    </div>
                    {s.delayHours > 0 ? (
                      <span className="font-mono text-[11px] font-medium text-rose-600 dark:text-rose-400">
                        +{s.delayHours}h slip
                      </span>
                    ) : (
                      <span className="text-[11px] text-emerald-600 dark:text-emerald-400">
                        On schedule
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3.5">
                    <RiskScoreBar score={s.riskScore} />
                  </td>
                  <td className="px-4 py-3.5 text-right font-mono text-slate-700 tabular-nums dark:text-slate-300">
                    {formatCurrency(s.valueEur)}
                  </td>
                  <td className="px-4 py-3.5 text-right">
                    <ArrowUpRight className="inline h-4 w-4 text-slate-400 dark:text-slate-500" />
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td
                    colSpan={9}
                    className="px-4 py-12 text-center text-xs text-slate-500 dark:text-slate-400"
                  >
                    No shipments match your current filter or search query.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
      <NewShipmentModal
        open={newOpen}
        onClose={() => setNewOpen(false)}
        hubs={hubs}
        inventory={inventory}
        backendConnected={backendConnected}
        onCreate={onCreateShipment}
      />

      <ImportCsvModal
        open={csvOpen}
        onClose={() => setCsvOpen(false)}
        backendConnected={backendConnected}
        onImport={onImportShipmentsCsv}
      />
    </div>
  );
}
