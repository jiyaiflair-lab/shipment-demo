import React, { useEffect, useMemo, useState } from 'react';
import { CheckCircle2, PackageCheck, RefreshCw, ShoppingCart } from 'lucide-react';
import { api } from '../api/client';
import PurchaseOrdersPanel from './PurchaseOrdersPanel';
import { AiBadge, StatusPill, formatCurrency } from './ui';

const SCENARIOS = [
  { label: 'Baseline', multiplier: 1.0 },
  { label: '+20% Surge', multiplier: 1.2 },
  { label: '-15% Dip', multiplier: 0.85 },
];

function ForecastChart({ series, safetyStock, darkMode }) {
  const [hoverIdx, setHoverIdx] = useState(null);

  const w = 640;
  const h = 230;
  const pad = { top: 20, right: 24, bottom: 32, left: 44 };
  const plotW = w - pad.left - pad.right;
  const plotH = h - pad.top - pad.bottom;

  const values = series.flatMap((d) =>
    [d.actual, d.forecast, d.low, d.high, safetyStock].filter((v) => v != null)
  );
  const minVal = Math.max(0, Math.floor(Math.min(...values) * 0.75));
  const maxVal = Math.ceil(Math.max(...values) * 1.1);
  const range = maxVal - minVal || 1;

  const xPos = (i) => pad.left + (i / (series.length - 1)) * plotW;
  const yPos = (val) => pad.top + plotH - ((val - minVal) / range) * plotH;

  const actualPoints = series
    .map((d, i) => (d.actual != null ? `${xPos(i)},${yPos(d.actual)}` : null))
    .filter(Boolean)
    .join(' ');

  const forecastPoints = series
    .map((d, i) => (d.forecast != null ? `${xPos(i)},${yPos(d.forecast)}` : null))
    .filter(Boolean)
    .join(' ');

  const bandItems = series
    .map((d, i) => ({ ...d, i }))
    .filter((d) => d.low != null && d.high != null);
  const bandPath =
    bandItems.length > 1
      ? [
          ...bandItems.map((d) => `${xPos(d.i)},${yPos(d.high)}`),
          ...bandItems.slice().reverse().map((d) => `${xPos(d.i)},${yPos(d.low)}`),
        ].join(' ')
      : '';

  const safetyY = yPos(safetyStock);
  const hovered = hoverIdx != null ? series[hoverIdx] : null;

  const gridStroke = darkMode ? '#1E293B' : '#E2E8F0';
  const actualStroke = darkMode ? '#E2E8F0' : '#0F172A';
  const forecastStroke = darkMode ? '#818CF8' : '#4F46E5';
  const dotRing = darkMode ? '#0F172A' : '#FFFFFF';

  return (
    <div className="relative">
      <svg viewBox={`0 0 ${w} ${h}`} className="w-full overflow-visible">
        {[0, 0.25, 0.5, 0.75, 1].map((t) => {
          const y = pad.top + t * plotH;
          const labelVal = Math.round(maxVal - t * range);
          return (
            <g key={t}>
              <line
                x1={pad.left}
                x2={w - pad.right}
                y1={y}
                y2={y}
                stroke={gridStroke}
                strokeDasharray="3 3"
              />
              <text
                x={pad.left - 8}
                y={y + 3}
                textAnchor="end"
                className="fill-slate-400 font-mono text-[10px] dark:fill-slate-500"
              >
                {labelVal}
              </text>
            </g>
          );
        })}

        {/* Safety Stock Threshold Line */}
        <line
          x1={pad.left}
          x2={w - pad.right}
          y1={safetyY}
          y2={safetyY}
          stroke="#F59E0B"
          strokeWidth="1.25"
          strokeDasharray="5 4"
        />
        <text
          x={w - pad.right}
          y={safetyY - 5}
          textAnchor="end"
          className="fill-amber-700 font-mono text-[10px] font-medium dark:fill-amber-400"
        >
          Safety Floor ({safetyStock})
        </text>

        {/* AI 95% Confidence Band */}
        {bandPath && (
          <polygon
            points={bandPath}
            fill="#6366F1"
            fillOpacity={darkMode ? '0.22' : '0.14'}
          />
        )}

        {/* Historical Demand Line */}
        <polyline
          fill="none"
          stroke={actualStroke}
          strokeWidth="2.25"
          strokeLinecap="round"
          strokeLinejoin="round"
          points={actualPoints}
        />

        {/* AI Forecast Line */}
        <polyline
          fill="none"
          stroke={forecastStroke}
          strokeWidth="2.25"
          strokeDasharray="5 4"
          strokeLinecap="round"
          strokeLinejoin="round"
          points={forecastPoints}
        />

        {series.map((d, i) => {
          const val = d.actual ?? d.forecast;
          const isForecast = d.actual == null;
          return (
            <g key={d.week}>
              <text
                x={xPos(i)}
                y={h - 8}
                textAnchor="middle"
                className={`font-mono text-[10px] ${
                  isForecast
                    ? 'fill-indigo-600 font-medium dark:fill-indigo-400'
                    : 'fill-slate-500 dark:fill-slate-400'
                }`}
              >
                {d.week}
              </text>
              <circle
                cx={xPos(i)}
                cy={yPos(val)}
                r={hoverIdx === i ? 5 : 3.25}
                fill={isForecast ? forecastStroke : actualStroke}
                stroke={dotRing}
                strokeWidth="1.5"
              />
              <rect
                x={xPos(i) - plotW / series.length / 2}
                y={pad.top}
                width={plotW / series.length}
                height={plotH}
                fill="transparent"
                className="cursor-crosshair"
                onMouseEnter={() => setHoverIdx(i)}
                onMouseLeave={() => setHoverIdx(null)}
              />
            </g>
          );
        })}
      </svg>

      {hovered && (
        <div className="pointer-events-none absolute right-4 top-2 rounded-lg border border-slate-200 bg-white/95 px-3 py-2 text-[11px] shadow-sm dark:border-slate-700 dark:bg-slate-900/95">
          <p className="font-mono font-semibold text-slate-900 dark:text-slate-100">
            {hovered.week}
          </p>
          {hovered.actual != null && (
            <p className="text-slate-700 dark:text-slate-300">
              Actual Demand: <strong className="font-mono">{hovered.actual} units</strong>
            </p>
          )}
          {hovered.forecast != null && hovered.actual == null && (
            <>
              <p className="text-indigo-700 dark:text-indigo-300">
                AI Forecast: <strong className="font-mono">{hovered.forecast} units</strong>
              </p>
              <p className="text-slate-500 dark:text-slate-400">
                95% Band:{' '}
                <span className="font-mono">
                  {hovered.low} – {hovered.high}
                </span>
              </p>
            </>
          )}
        </div>
      )}
    </div>
  );
}

export default function InventoryView({
  inventory,
  purchaseOrders = [],
  userName,
  searchQuery,
  darkMode,
  backendConnected,
  onDraftPo,
  onForecastAll,
  onSendPo,
  onReceivePo,
}) {
  const [selectedSku, setSelectedSku] = useState(inventory[0]?.sku);
  const [multiplier, setMultiplier] = useState(1.0);
  const [simResult, setSimResult] = useState(null);
  const [runningAll, setRunningAll] = useState(false);
  const [modelMeta, setModelMeta] = useState(null);

  useEffect(() => {
    if (!backendConnected) return;
    api
      .getForecastModelInfo()
      .then((info) => setModelMeta(info))
      .catch(() => {});
  }, [backendConnected]);

  const filtered = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return inventory;
    return inventory.filter((item) =>
      `${item.sku} ${item.name} ${item.warehouse} ${item.status}`.toLowerCase().includes(q)
    );
  }, [inventory, searchQuery]);

  const active =
    inventory.find((i) => i.sku === selectedSku) || filtered[0] || inventory[0];

  // Reset scenario when switching SKUs
  useEffect(() => {
    setMultiplier(1.0);
    setSimResult(null);
  }, [active?.sku]);

  // Run live scikit-learn scenario simulation when multiplier != 1.0
  useEffect(() => {
    if (!active?.sku || multiplier === 1.0) {
      setSimResult(null);
      return;
    }
    if (!backendConnected) {
      // Offline preview fallback
      const scaledSeries = active.series.map((pt) =>
        pt.actual == null
          ? {
              ...pt,
              forecast: Math.round(pt.forecast * multiplier),
              low: Math.round(pt.low * multiplier),
              high: Math.round(pt.high * multiplier),
            }
          : pt
      );
      setSimResult({
        ...active,
        stockoutInDays: Number((active.stockoutInDays / multiplier).toFixed(1)),
        recommendedReorder: Math.round((active.recommendedReorder * multiplier) / 50) * 50,
        series: scaledSeries,
      });
      return;
    }

    let cancelled = false;
    api
      .simulateInventory(active.sku, multiplier)
      .then((res) => {
        if (!cancelled) setSimResult(res);
      })
      .catch(() => {
        if (!cancelled) setSimResult(null);
      });
    return () => {
      cancelled = true;
    };
  }, [active?.sku, multiplier, backendConnected]);

  const handleForecastAllClick = async () => {
    if (!onForecastAll) return;
    setRunningAll(true);
    try {
      await onForecastAll();
      setMultiplier(1.0);
      setSimResult(null);
    } finally {
      setRunningAll(false);
    }
  };

  const viewData = simResult ? { ...active, ...simResult } : active;

  return (
    <div className="space-y-6">
      {/* SKU Health Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-card dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-3.5 dark:border-slate-800">
          <div>
            <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
              Warehouse Inventory Health
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {modelMeta
                ? `${modelMeta.modelVersion} · MAE ±${modelMeta.metrics?.mae} units`
                : 'Select a SKU below to inspect its AI demand curve and reorder recommendation'}
            </p>
          </div>
          <div className="flex items-center gap-2">
            {backendConnected && onForecastAll && (
              <button
                onClick={handleForecastAllClick}
                disabled={runningAll}
                className="inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 transition hover:border-indigo-300 hover:text-indigo-700 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:border-indigo-600"
              >
                <RefreshCw
                  className={`h-3 w-3 ${runningAll ? 'animate-spin text-indigo-500' : ''}`}
                />
                {runningAll ? 'Forecasting…' : 'Re-run Forecast'}
              </button>
            )}
            <AiBadge label="Scikit-Learn Quantile" subtle />
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50/80 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-900/80 dark:text-slate-400">
                <th className="px-4 py-3">SKU &amp; Item</th>
                <th className="px-4 py-3">Warehouse</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">On Hand</th>
                <th className="px-4 py-3 text-right">Safety Floor</th>
                <th className="px-4 py-3">Days of Supply</th>
                <th className="px-4 py-3 text-right">Rec. Reorder</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {filtered.map((item) => {
                const isSelected = item.sku === active?.sku;
                const dosPct = Math.min(100, Math.round((item.stockoutInDays / 21) * 100));
                const barTone =
                  item.stockoutInDays <= 6
                    ? 'bg-rose-500'
                    : item.stockoutInDays <= 12
                    ? 'bg-amber-500'
                    : 'bg-emerald-500';

                return (
                  <tr
                    key={item.sku}
                    onClick={() => setSelectedSku(item.sku)}
                    className={`cursor-pointer transition ${
                      isSelected
                        ? 'bg-indigo-50/40 dark:bg-indigo-950/30'
                        : 'hover:bg-slate-50 dark:hover:bg-slate-800/50'
                    }`}
                  >
                    <td className="px-4 py-3.5">
                      <div className="font-mono font-semibold text-slate-900 dark:text-slate-100">
                        {item.sku}
                      </div>
                      <div className="text-slate-600 dark:text-slate-400">{item.name}</div>
                    </td>
                    <td className="px-4 py-3.5 text-slate-600 dark:text-slate-400">
                      {item.warehouse}
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusPill status={item.poDrafted ? 'PO Drafted' : item.status} />
                    </td>
                    <td className="px-4 py-3.5 text-right font-mono font-medium text-slate-900 tabular-nums dark:text-slate-100">
                      <div>{item.currentStock}</div>
                      {item.inboundQty > 0 && (
                        <div
                          className={`mt-0.5 text-[10px] font-medium ${
                            item.inboundDelayedQty > 0
                              ? 'text-amber-600 dark:text-amber-400'
                              : 'text-emerald-600 dark:text-emerald-400'
                          }`}
                          title={
                            item.inboundDelayedQty > 0
                              ? `${item.inboundDelayedQty} inbound units are delayed/at risk`
                              : 'On-time inbound shipment units'
                          }
                        >
                          +{item.inboundQty} inbound
                          {item.inboundDelayedQty > 0 ? ' ⚠' : ''}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3.5 text-right font-mono text-slate-500 tabular-nums dark:text-slate-400">
                      {item.safetyStock}
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2">
                        <div className="h-1.5 w-20 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                          <div
                            className={`h-full rounded-full ${barTone}`}
                            style={{ width: `${dosPct}%` }}
                          />
                        </div>
                        <span className="font-mono text-[11px] text-slate-700 tabular-nums dark:text-slate-300">
                          {item.stockoutInDays}d
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-3.5 text-right font-mono font-semibold text-indigo-700 tabular-nums dark:text-indigo-400">
                      {item.recommendedReorder > 0 ? `+${item.recommendedReorder}` : '—'}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Bottom Split: Demand Forecast Chart + Smart Reorder Card */}
      {viewData && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-card dark:border-slate-800 dark:bg-slate-900 lg:col-span-8">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Demand Forecast · {viewData.sku} ({viewData.name})
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  6-week historical actuals vs. 4-week AI forecast with 95% confidence band
                </p>
              </div>

              {/* Interactive Demand Scenario Toggle */}
              <div className="flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-0.5 dark:border-slate-700 dark:bg-slate-800">
                {SCENARIOS.map((sc) => {
                  const isOn = multiplier === sc.multiplier;
                  return (
                    <button
                      key={sc.label}
                      onClick={() => setMultiplier(sc.multiplier)}
                      className={`rounded-md px-2.5 py-1 text-[11px] font-medium transition ${
                        isOn
                          ? 'bg-indigo-600 text-white shadow-sm'
                          : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
                      }`}
                    >
                      {sc.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="mb-2 flex items-center gap-4 text-[11px] text-slate-600 dark:text-slate-400">
              <span className="flex items-center gap-1.5">
                <span className="h-0.5 w-4 bg-slate-900 dark:bg-slate-200" /> Actual
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-0.5 w-4 border-t-2 border-dashed border-indigo-600 dark:border-indigo-400" />{' '}
                AI Forecast
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-3 rounded-sm bg-indigo-200 dark:bg-indigo-500/40" />{' '}
                95% Interval
              </span>
            </div>

            <ForecastChart
              series={viewData.series}
              safetyStock={viewData.safetyStock}
              darkMode={darkMode}
            />
          </div>

          {/* Reorder Recommendation Card */}
          <div className="flex flex-col justify-between rounded-xl border border-indigo-200/80 bg-white p-5 shadow-card dark:border-indigo-900/60 dark:bg-slate-900 lg:col-span-4">
            <div>
              <div className="flex items-center justify-between">
                <AiBadge label={`Reorder Engine · ${viewData.aiConfidence}% conf.`} />
                <span className="font-mono text-[11px] text-slate-500 dark:text-slate-400">
                  DoS: {viewData.stockoutInDays}d · LT: {viewData.leadTimeDays}d
                </span>
              </div>

              <h3 className="mt-3 text-sm font-semibold text-slate-900 dark:text-slate-100">
                Replenishment Recommendation
              </h3>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
                {viewData.forecastNote}
              </p>

              <div className="mt-4 space-y-2 rounded-lg border border-slate-100 bg-slate-50 p-3 text-xs dark:border-slate-800 dark:bg-slate-950/60">
                <div className="flex justify-between">
                  <span className="text-slate-500 dark:text-slate-400">Supplier</span>
                  <span className="font-medium text-slate-900 dark:text-slate-100">
                    {viewData.supplier}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500 dark:text-slate-400">
                    Recommended Qty
                  </span>
                  <span className="font-mono font-semibold text-indigo-700 dark:text-indigo-400">
                    {viewData.recommendedReorder} units
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500 dark:text-slate-400">
                    Estimated PO Value
                  </span>
                  <span className="font-mono font-medium text-slate-900 dark:text-slate-100">
                    {formatCurrency(viewData.recommendedReorder * viewData.unitCost)}
                  </span>
                </div>
              </div>
            </div>

            <div className="mt-5">
              {active.poDrafted ? (
                <div className="flex items-center justify-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 py-2.5 text-xs font-medium text-emerald-800 dark:border-emerald-900/60 dark:bg-emerald-950/40 dark:text-emerald-300">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                  Purchase Order Drafted
                </div>
              ) : viewData.recommendedReorder > 0 ? (
                <button
                  onClick={() => onDraftPo(active.sku)}
                  className="flex w-full items-center justify-center gap-2 rounded-lg bg-slate-900 py-2.5 text-xs font-medium text-white transition hover:bg-slate-800 dark:bg-indigo-600 dark:hover:bg-indigo-500"
                >
                  <ShoppingCart className="h-3.5 w-3.5" />
                  Approve &amp; Draft PO ({viewData.recommendedReorder} units)
                </button>
              ) : (
                <div className="flex items-center justify-center gap-2 rounded-lg border border-slate-200 bg-slate-50 py-2.5 text-xs font-medium text-slate-600 dark:border-slate-800 dark:bg-slate-950/50 dark:text-slate-400">
                  <PackageCheck className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                  Stock Level Optimal
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Purchase Orders & Replenishment Lifecycle */}
      <PurchaseOrdersPanel
        purchaseOrders={purchaseOrders}
        backendConnected={backendConnected}
        userName={userName}
        onSendPo={onSendPo}
        onReceivePo={onReceivePo}
      />
    </div>
  );
}
