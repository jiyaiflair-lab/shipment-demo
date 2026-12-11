import React, { useEffect, useState } from 'react';
import {
  Sparkles,
  ArrowRight,
  Clock,
  AlertTriangle,
  CheckCircle2,
  X,
  TrendingUp,
  Play,
  Pause,
  SkipForward,
  Navigation,
} from 'lucide-react';
import { api } from '../api/client';
import { HUBS } from '../data/controlTowerData';
import EuropeMap from './EuropeMap';
import { AiBadge, RiskScoreBar, Sparkline, StatusPill, formatCurrency } from './ui';

export default function OverviewView({
  hubs = HUBS,
  shipments,
  inventory,
  exceptions,
  darkMode,
  backendConnected,
  onSelectShipment,
  onNavigate,
  onAskCopilot,
  onTelemetryTick,
}) {
  const [briefDismissed, setBriefDismissed] = useState(false);
  const [weatherByHub, setWeatherByHub] = useState({});
  const [roadRoutes, setRoadRoutes] = useState({});
  const [liveFeedOn, setLiveFeedOn] = useState(false);
  const [ticking, setTicking] = useState(false);

  const corridorSignature = shipments
    .filter((s) => s.mode === 'Road' && s.status !== 'Delivered')
    .map((s) => `${s.originId}->${s.destId}`)
    .sort()
    .join(',');

  useEffect(() => {
    if (!backendConnected) return;
    api
      .getEuropeWeather()
      .then((res) => {
        if (res?.configured && res.hubs?.length) {
          setWeatherByHub(Object.fromEntries(res.hubs.map((h) => [h.hubId, h])));
        }
      })
      .catch(() => {});
  }, [backendConnected]);

  useEffect(() => {
    if (!backendConnected) return;
    api
      .getEuropeRoutes()
      .then((corridors) => {
        if (Array.isArray(corridors)) {
          setRoadRoutes(Object.fromEntries(corridors.map((c) => [c.key, c])));
        }
      })
      .catch(() => {});
  }, [backendConnected, corridorSignature]);

  useEffect(() => {
    if (!liveFeedOn || !onTelemetryTick) return undefined;
    const timer = setInterval(() => {
      onTelemetryTick();
    }, 5000);
    return () => clearInterval(timer);
  }, [liveFeedOn, onTelemetryTick]);

  const handleManualTick = async () => {
    if (!onTelemetryTick || ticking) return;
    setTicking(true);
    try {
      await onTelemetryTick();
    } finally {
      setTicking(false);
    }
  };

  const osrmActive = Object.keys(roadRoutes).length > 0;

  const activeCount = shipments.filter((s) => s.status !== 'Delivered').length;
  const atRiskShipments = shipments.filter(
    (s) => s.status === 'At Risk' || s.status === 'Delayed'
  );
  const openExceptions = exceptions.filter((e) => e.status === 'Open');
  const stockoutSkus = inventory.filter((i) => i.status === 'Stockout Risk');
  const otdRate = Math.round(
    (shipments.filter((s) => s.delayHours === 0).length / shipments.length) * 100
  );

  const kpis = [
    {
      label: 'On-Time Delivery (OTD)',
      value: `${otdRate}%`,
      delta: '+2.4% vs last wk',
      points: [86, 88, 87, 90, 91, 89, otdRate],
      color: '#10B981',
    },
    {
      label: 'Active Shipments',
      value: `${activeCount}`,
      delta: `${shipments.length} total tracked`,
      points: [4, 5, 5, 6, 5, 6, activeCount],
      color: darkMode ? '#94A3B8' : '#0F172A',
    },
    {
      label: 'Predicted Delays (48h)',
      value: `${atRiskShipments.length}`,
      delta: 'XGBoost 89% avg conf.',
      points: [2, 1, 2, 3, 2, 3, atRiskShipments.length],
      color: darkMode ? '#818CF8' : '#4F46E5',
    },
    {
      label: 'Open Exceptions',
      value: `${openExceptions.length}`,
      delta: `${stockoutSkus.length} SKU stockout alerts`,
      points: [5, 4, 4, 3, 4, 3, openExceptions.length],
      color: '#F43F5E',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Modest Morning Brief (AI-aware, human tone) */}
      {!briefDismissed && (
        <div className="relative rounded-xl border border-indigo-200/70 bg-gradient-to-r from-indigo-50/70 via-white to-white p-4 shadow-card dark:border-indigo-900/60 dark:from-indigo-950/40 dark:via-slate-900 dark:to-slate-900">
          <button
            onClick={() => setBriefDismissed(true)}
            className="absolute right-3 top-3 rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800 dark:hover:text-slate-300"
            title="Dismiss brief"
          >
            <X className="h-4 w-4" />
          </button>
          <div className="flex flex-wrap items-start gap-3 pr-8">
            <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-100 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
              <Sparkles className="h-4 w-4" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                  Afternoon Operations Brief
                </span>
                <AiBadge label="RAG + ML Summary" subtle />
              </div>
              <p className="mt-1 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                TEN-T road corridors across Central Europe are steady, with{' '}
                <strong className="font-medium text-slate-900 dark:text-slate-100">
                  {atRiskShipments.length} high-priority transit risks
                </strong>{' '}
                needing review (<span className="font-mono">SHP-4108</span> Rotterdam
                Maasvlakte backlog and <span className="font-mono">SHP-4092</span> Brenner
                Pass cold-chain hold) and{' '}
                <strong className="font-medium text-slate-900 dark:text-slate-100">
                  {stockoutSkus.length} SKUs below safety stock
                </strong>
                .
              </p>
              <div className="mt-2.5 flex flex-wrap items-center gap-2">
                <button
                  onClick={() => onNavigate('risk')}
                  className="inline-flex items-center gap-1 rounded-md bg-slate-900 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-slate-800 dark:bg-indigo-600 dark:hover:bg-indigo-500"
                >
                  Review Mitigations
                  <ArrowRight className="h-3 w-3" />
                </button>
                <button
                  onClick={() =>
                    onAskCopilot(
                      'Give me a 3-point action plan for today’s critical shipments and SKU-402.'
                    )
                  }
                  className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-white px-2.5 py-1 text-[11px] font-medium text-indigo-700 hover:bg-indigo-50 dark:border-indigo-800/70 dark:bg-slate-800 dark:text-indigo-300 dark:hover:bg-slate-700"
                >
                  Ask Copilot for Action Plan
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 4 Modest KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map((kpi) => (
          <div
            key={kpi.label}
            className="rounded-xl border border-slate-200 bg-white p-4 shadow-card dark:border-slate-800 dark:bg-slate-900"
          >
            <div className="flex items-start justify-between">
              <div>
                <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
                  {kpi.label}
                </p>
                <p className="mt-1.5 font-mono text-2xl font-semibold tracking-tight text-slate-900 tabular-nums dark:text-slate-100">
                  {kpi.value}
                </p>
              </div>
              <Sparkline points={kpi.points} color={kpi.color} />
            </div>
            <div className="mt-3 flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400">
              <TrendingUp className="h-3 w-3 text-slate-400 dark:text-slate-500" />
              <span>{kpi.delta}</span>
            </div>
          </div>
        ))}
      </div>

      {/* Main Split: Corridor Map + Priority Attention Feed */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Interactive Clean Corridor Network Map */}
        <div className="flex flex-col rounded-xl border border-slate-200 bg-white p-5 shadow-card dark:border-slate-800 dark:bg-slate-900 lg:col-span-7">
          <div className="mb-3 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                  Active Corridor Network
                </h2>
                {osrmActive && (
                  <span className="inline-flex items-center gap-1 rounded-md bg-indigo-50 px-2 py-0.5 text-[10px] font-medium text-indigo-700 ring-1 ring-indigo-200 dark:bg-indigo-950/60 dark:text-indigo-300 dark:ring-indigo-800">
                    <Navigation className="h-2.5 w-2.5" />
                    OSRM Highways
                  </span>
                )}
              </div>

              {onTelemetryTick && (
                <div className="flex items-center gap-1.5">
                  <button
                    onClick={() => setLiveFeedOn((v) => !v)}
                    className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-[11px] font-medium transition ${
                      liveFeedOn
                        ? 'bg-emerald-600 text-white hover:bg-emerald-700'
                        : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                    }`}
                  >
                    {liveFeedOn ? (
                      <>
                        <Pause className="h-3 w-3" />
                        Pause Feed
                      </>
                    ) : (
                      <>
                        <Play className="h-3 w-3" />
                        Live Feed
                      </>
                    )}
                  </button>
                  <button
                    onClick={handleManualTick}
                    disabled={ticking}
                    title="Advance active shipments one checkpoint"
                    className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                  >
                    <SkipForward className="h-3 w-3" />
                    Step
                  </button>
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500 dark:text-slate-400">
              <span>Click any corridor pill or hub to inspect transit telemetry</span>
              <div className="flex items-center gap-3">
                <span className="flex items-center gap-1">
                  <span className="h-2 w-2 rounded-full bg-emerald-500" /> On Track
                </span>
                <span className="flex items-center gap-1">
                  <span className="h-2 w-2 rounded-full bg-amber-500" /> At Risk
                </span>
                <span className="flex items-center gap-1">
                  <span className="h-2 w-2 rounded-full bg-rose-500" /> Delayed
                </span>
              </div>
            </div>
          </div>

          <EuropeMap
            hubs={hubs}
            shipments={shipments}
            weatherByHub={weatherByHub}
            roadRoutes={roadRoutes}
            darkMode={darkMode}
            onSelectShipment={onSelectShipment}
          />
        </div>

        {/* Priority Attention Queue */}
        <div className="flex flex-col rounded-xl border border-slate-200 bg-white p-5 shadow-card dark:border-slate-800 dark:bg-slate-900 lg:col-span-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                Needs Human Attention
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Ranked by ML risk score and SLA impact
              </p>
            </div>
            <button
              onClick={() => onNavigate('exceptions')}
              className="text-xs font-medium text-indigo-600 hover:text-indigo-700 dark:text-indigo-400 dark:hover:text-indigo-300"
            >
              View all →
            </button>
          </div>

          <div className="flex-1 space-y-3">
            {atRiskShipments.map((shp) => (
              <div
                key={shp.id}
                onClick={() => onSelectShipment(shp)}
                className="group cursor-pointer rounded-xl border border-slate-200/90 p-3.5 transition hover:border-indigo-300 hover:bg-indigo-50/20 dark:border-slate-800 dark:hover:border-indigo-700 dark:hover:bg-indigo-950/30"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-slate-900 dark:text-slate-100">
                      {shp.id}
                    </span>
                    <StatusPill status={shp.status} />
                  </div>
                  <RiskScoreBar score={shp.riskScore} />
                </div>

                <p className="mt-2 text-xs font-medium text-slate-800 dark:text-slate-200">
                  {shp.cargo} · {shp.origin} → {shp.destination}
                </p>
                <p className="mt-1 line-clamp-2 text-[11px] leading-relaxed text-slate-500 dark:text-slate-400">
                  {shp.aiSummary}
                </p>

                <div className="mt-2.5 flex items-center justify-between border-t border-slate-100 pt-2 text-[11px] dark:border-slate-800">
                  <span className="flex items-center gap-1 text-slate-500 dark:text-slate-400">
                    <Clock className="h-3 w-3 text-slate-400 dark:text-slate-500" />
                    AI ETA:{' '}
                    <strong className="text-slate-700 dark:text-slate-200">
                      {shp.predictedEta}
                    </strong>
                  </span>
                  <span className="font-mono text-slate-500 dark:text-slate-400">
                    {formatCurrency(shp.valueEur)}
                  </span>
                </div>
              </div>
            ))}

            {/* Stockout Quick Alert */}
            {stockoutSkus.slice(0, 1).map((sku) => (
              <div
                key={sku.sku}
                onClick={() => onNavigate('inventory')}
                className="cursor-pointer rounded-xl border border-rose-200/70 bg-rose-50/30 p-3.5 transition hover:border-rose-300 dark:border-rose-900/60 dark:bg-rose-950/25 dark:hover:border-rose-700"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <AlertTriangle className="h-3.5 w-3.5 text-rose-600 dark:text-rose-400" />
                    <span className="font-mono text-xs font-semibold text-slate-900 dark:text-slate-100">
                      {sku.sku}
                    </span>
                    <StatusPill status={sku.status} />
                  </div>
                  <span className="font-mono text-[11px] font-medium text-rose-700 dark:text-rose-400">
                    {sku.stockoutInDays}d left
                  </span>
                </div>
                <p className="mt-1.5 text-xs font-medium text-slate-800 dark:text-slate-200">
                  {sku.name}
                </p>
                <p className="mt-0.5 text-[11px] text-slate-600 dark:text-slate-400">
                  {sku.currentStock} units on hand vs {sku.safetyStock} safety stock ·
                  Recommended reorder:{' '}
                  <strong className="text-slate-800 dark:text-slate-200">
                    {sku.recommendedReorder} units
                  </strong>
                </p>
              </div>
            ))}

            {atRiskShipments.length === 0 && (
              <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 py-10 text-center dark:border-slate-800">
                <CheckCircle2 className="h-7 w-7 text-emerald-500" />
                <p className="mt-2 text-xs font-medium text-slate-800 dark:text-slate-200">
                  All active corridors operating within SLA
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
